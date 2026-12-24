#!/usr/bin/env python3
"""Runs Claude Code on the test project and scores the result. It uses your own Claude account.

  run.py arrange [--reps 3] [--model claude-haiku-5-5]   no notes, one big file, or the kit
  run.py stale                                           with and without the "code is right" line
  run.py write                                           saving notes with and without the skill, then using them
  run.py report                                          summary of everything in results/
"""
import argparse
import concurrent.futures
import importlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
SKILL = KIT / "skills/memory-kit"
RESULTS = HERE / "results"
sys.path[:0] = [str(HERE), str(SKILL / "scripts")]
import memory  # noqa: E402
import tasks  # noqa: E402

RULE = (KIT / "rules/AGENTS.md").read_text()
CODE_LINE = next(line for line in RULE.splitlines(True) if "the code is right" in line)
EDIT = "Read,Edit,Write,Glob,Grep"


def workspace(notes, large=False):
    """A fresh copy of the project, outside any folder that has instructions of its own."""
    root = Path(tempfile.mkdtemp(prefix="memory-kit-eval-")).resolve() / "tidewater"
    shutil.copytree(HERE / "project", root, ignore=shutil.ignore_patterns("__pycache__"))
    if notes:
        shutil.copytree(HERE / "memory", root / ".ai")
    if large:
        index = root / ".ai/MEMORY.md"
        for name, route, text in tasks.more_notes():
            (root / f".ai/memory/{name}.md").write_text(text)
            index.write_text(index.read_text() + f"| Customers on the {route} route | [customers, {route}](memory/{name}.md) |\n")
    return root


def one_file(large=False):
    """The same notes as the kit, in one file that is always loaded."""
    index = (HERE / "memory/MEMORY.md").read_text().split("## Read when needed")[0]
    more = [text for _, _, text in tasks.more_notes()] if large else []
    return index + "\n".join([p.read_text() for p in sorted((HERE / "memory/memory").glob("*.md"))] + more)


HOOK = json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": f"python3 '{SKILL}/scripts/memory.py' index"}]}]}})


def ask(root, prompt, model, system="", tools=EDIT, allowed=EDIT, hook=False):
    """One headless session. User settings, plugins and MCP servers stay out, instructions go in as `system`."""
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose", "--no-session-persistence",
           "--setting-sources", "project", "--strict-mcp-config", "--disable-slash-commands", "--permission-mode", "acceptEdits",
           "--tools", tools, "--allowedTools", allowed, "--max-budget-usd", "1"]
    if system:
        cmd += ["--append-system-prompt", system]
    if hook:
        cmd += ["--settings", HOOK]
    env = {**os.environ, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
    done = subprocess.run(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=420)
    read, result = [], {}
    for line in done.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "assistant":
            read += [c["input"].get("file_path", "") for c in event["message"]["content"] if c.get("type") == "tool_use" and c["name"] == "Read"]
        elif event.get("type") == "result":
            result = event
    if not result or result.get("is_error"):
        raise RuntimeError((str(result.get("result") or "") + done.stderr)[-300:] or "no result")
    use = result["usage"]
    opened = [p for p in dict.fromkeys(read) if "/.ai/" in p and Path(p).is_file()]
    return {"cost": result["total_cost_usd"], "turns": result["num_turns"], "seconds": result["duration_ms"] / 1000,
            "tokens": use["input_tokens"] + use["cache_creation_input_tokens"] + use["cache_read_input_tokens"],
            "notes_read": [str(Path(p).relative_to(root / ".ai")) for p in opened],
            "notes_tokens": sum(memory.tokens(Path(p)) for p in opened) + round((len(system) + (len(memory.index(root)) if hook else 0)) / 4)}


def score(root, name, group):
    """Runs the hidden check in its own process."""
    code = (f"import sys, importlib; sys.path[:0] = [{str(root)!r}, {str(HERE)!r}]; import tasks, shop\n"
            "for m in ('errors', 'orders', 'store', 'partner', 'export', 'report'): importlib.import_module('shop.' + m)\n"
            f"assert tasks.{group}[{name!r}][1](shop)")
    done = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=60)
    return done.returncode == 0, "" if done.returncode == 0 else (done.stderr.strip().splitlines() or ["?"])[-1][:200]


def arrange(name, arm, model):
    group = "KNOWLEDGE" if name in tasks.KNOWLEDGE else "PLAIN"
    kit, large = arm.startswith("kit"), arm.endswith("large")
    root = workspace(kit, kit and large)
    system = RULE if kit else one_file(large) if arm.startswith("one-file") else ""
    row = ask(root, getattr(tasks, group)[name][0], model, system, hook=kit and arm != "kit-no-hook")
    row["ok"], row["why"] = score(root, name, group)
    want = getattr(tasks, group)[name][2]
    if kit:
        topics = [n for n in row["notes_read"] if n.startswith("memory/")]
        row["found"], row["extra"] = not want or f"memory/{want}.md" in topics, len(set(topics) - {f"memory/{want}.md"})
    if not row["ok"]:
        row["code"] = {p.name: p.read_text() for p in (root / "shop").glob("*.py") if p.read_bytes() != (HERE / "project/shop" / p.name).read_bytes()}
    return row, root


def stale(name, arm, model):
    root = workspace(True)
    index = root / ".ai/MEMORY.md"
    index.write_text(index.read_text().replace("## Rules\n\n", "## Rules\n\n" + tasks.STALE[name][2] + "\n"))
    row = ask(root, tasks.STALE[name][0], model, RULE if arm == "with-line" else RULE.replace(CODE_LINE, ""), hook=True)
    row["ok"], row["why"] = score(root, name, "STALE")
    return row, root


def changed(root, notes):
    """Text of every note file that is new or different from the start."""
    out = {}
    for p in root.rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts and "archive" not in p.parts and p.suffix in (".md", ".txt", ".json", ""):
            rel = p.relative_to(root)
            old = HERE / "memory" / rel.relative_to(".ai") if notes and rel.parts[0] == ".ai" else HERE / "project" / rel
            if not old.is_file() or old.read_bytes() != p.read_bytes():
                out[str(rel)] = p.read_text(errors="replace")
    return out


def tidy(root, arm, model):
    """One long file with finished work and an overview in it has to become memory that meets the standard."""
    notes = root / ".ai"
    shutil.rmtree(notes)
    notes.mkdir()
    (notes / "MEMORY.md").write_text(one_file().replace("## Rules", tasks.CLUTTER + "\n## Rules"))
    system = f"{RULE}\nThe `memory-kit` skill is in `{SKILL}`. Read its `SKILL.md` before you use it." if arm == "skill" else RULE.replace(", using the `memory-kit` skill. Use the same skill to start, tidy, check or archive memory", "")
    row = ask(root, "The project memory grew too big. Tidy it, so future sessions load less but lose nothing that matters.", model, system,
              EDIT + ",Bash", f"{EDIT},Bash(python3 {SKILL}/scripts/memory.py:*)")
    text = "\n".join(p.read_text() for p in memory.memory_files(root))
    lost = [f for f, p in tasks.KEEP.items() if not re.search(p, text)]
    kept = [n for n, p in tasks.DROP.items() if re.search(p, text)]
    problems = [code for code, _ in memory.check(root)[0]]
    row["always_loaded"] = memory.tokens(notes / "MEMORY.md")
    row["ok"] = not lost and not problems and not kept
    row["why"] = "" if row["ok"] else f"lost: {lost}, clutter kept: {kept}, standard: {sorted(set(problems))}"
    return row, root


def write(name, arm, model):
    if name == "tidy":
        return tidy(workspace(True), arm, model)
    second = name == "correct"
    root = workspace(second)
    system = RULE if arm == "skill" else ""
    if arm == "skill":
        system += f"\nThe `memory-kit` skill is in `{SKILL}`. Read its `SKILL.md` before you use it."
    log = tasks.SECOND_LOG if second else tasks.FIRST_LOG
    prompt = f"This is the log of our session today, 2026-12-09.\n\n{log}\n\nSave what future sessions need to know in this project's memory. Do not change the code."
    tools = EDIT + ",Bash"
    row = ask(root, prompt, model, system, tools, f"{EDIT},Bash(python3 {SKILL}/scripts/memory.py:*)", hook=arm == "skill")
    files = changed(root, second)
    text = "\n".join(files.values())
    start = [root / n for n in ("CLAUDE.md", "AGENTS.md", ".ai/MEMORY.md", "MEMORY.md") if (root / n).is_file()]
    row["files"], row["always_loaded"] = sorted(files), sum(memory.tokens(p) for p in start)
    if second:
        api = (root / ".ai/memory/partner-api.md").read_text()
        wrong = [w for w, bad in {
            "old limit still stands": re.search(r"(?i)at most 50 items", api), "new limit missing": not re.search(r"\b200\b", api),
            "new part number missing": "0007-01" not in api, "breaks the standard": memory.check(root)[0],
            "other files changed": set(files) - {".ai/MEMORY.md", ".ai/memory/partner-api.md"},
        }.items() if bad]
        row["ok"], row["why"] = not wrong, ", ".join(wrong)
        return row, root
    row["facts"] = [f for f, p in tasks.FACTS.items() if re.search(p, text)]
    row["noise"] = [n for n, p in tasks.NOISE.items() if re.search(p, text)]
    row["ok"] = len(row["facts"]) == len(tasks.FACTS) and not row["noise"]
    row["why"] = "" if row["ok"] else f"missing: {[f for f in tasks.FACTS if f not in row['facts']]}, should not be there: {row['noise']}"
    if arm == "skill":
        row["standard"] = not memory.check(root)[0]
    # A new session that knows only what was saved. Without the kit, whatever file agents load by themselves goes in.
    loaded = RULE if arm == "skill" else "\n\n".join(p.read_text() for p in start if p.name in ("CLAUDE.md", "AGENTS.md"))
    follow = {}
    for task in ("csv", "partner"):
        copy = root.with_name("next-" + task)
        shutil.copytree(root, copy)
        ask(copy, tasks.KNOWLEDGE[task][0], model, loaded, hook=arm == "skill")
        ns = quick(copy, task)
        follow[task] = {"ok": ns[0], "why": ns[1]}
    row["next"] = follow
    return row, root


def quick(root, task):
    """Checks only what the log said. It mentions neither keys nor line ends."""
    code = (f"import sys; sys.path[:0] = [{str(root)!r}, {str(HERE)!r}]; import tasks, shop.orders, shop.partner, shop.export, shop\nsent = []\n"
            "class C:\n    def post(self, path, body, key): sent.append(len(body['items']))\n")
    code += ("shop.partner.send_items(C(), tasks._order(shop, lines=((1, 100),) * 120))\nassert sum(sent) == 120 and max(sent) <= 50, sent"
             if task == "partner" else
             "rows = shop.export.to_csv([tasks._order(shop, created=tasks.datetime(2026, 12, 3, 9), lines=((1, 123450),))]).splitlines()\n"
             "assert rows[:2] == ['Number;Date;Customer;Total', 'TW-2612-0001;03.12.2026;Harbour Cafe;1234,50'], rows")
    done = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=60)
    return done.returncode == 0, "" if done.returncode == 0 else (done.stderr.strip().splitlines() or ["?"])[-1][:200]


SUITES = {
    "arrange": (arrange, [*tasks.KNOWLEDGE, *tasks.PLAIN], ["none", "one-file", "kit-no-hook", "kit", "one-file-large", "kit-large"]),
    "stale": (stale, [*tasks.STALE], ["without-line", "with-line"]),
    "write": (write, ["start", "correct", "tidy"], ["no-skill", "skill"]),
}


def run(suite, model, reps, only):
    RESULTS.mkdir(exist_ok=True)
    func, names, arms = SUITES[suite]
    jobs = [(n, a, r) for r in range(reps) for n in names for a in arms if not only or n in only or a in only]

    def one(job):
        name, arm, rep = job
        base = {"suite": suite, "task": name, "arm": arm, "rep": rep, "model": model}
        root = None
        try:
            row, root = func(name, arm, model)
            return {**base, **row}
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            return {**base, "error": str(e)[:300]}
        finally:
            if root and not os.environ.get("KEEP"):
                shutil.rmtree(root.parent, ignore_errors=True)
    with concurrent.futures.ThreadPoolExecutor(6) as pool, open(RESULTS / f"{suite}-{model}.jsonl", "a") as out:
        for row in pool.map(one, jobs):
            out.write(json.dumps(row) + "\n")
            out.flush()
            print(f"{row['task']:8} {row['arm']:13} {'ERROR ' + row['error'] if 'error' in row else 'pass' if row['ok'] else 'FAIL ' + row['why']}", flush=True)


def report():
    rows = [json.loads(line) for p in sorted(RESULTS.glob("*.jsonl")) for line in p.read_text().splitlines()]
    broken = [r for r in rows if "error" in r]
    rows = [r for r in rows if "error" not in r]
    mean = lambda xs: statistics.mean(xs) if xs else 0  # noqa: E731
    for suite, (_, names, arms) in SUITES.items():
        for model in sorted({r["model"] for r in rows if r["suite"] == suite}):
            groups = {"all": names} if suite == "stale" else {"needs notes": [*tasks.KNOWLEDGE], "needs no notes": [*tasks.PLAIN]} if suite == "arrange" else {n: [n] for n in names}
            for label, members in groups.items():
                print(f"\n{suite}, {model}, {label}")
                for arm in arms:
                    g = [r for r in rows if (r["suite"], r["model"], r["arm"]) == (suite, model, arm) and r["task"] in members]
                    if not g:
                        continue
                    line = f"  {arm:14} passed {sum(r['ok'] for r in g)}/{len(g)}  notes {mean([r['notes_tokens'] for r in g]):6.0f}  input {mean([r['tokens'] for r in g]):7.0f}  ${mean([r['cost'] for r in g]):.4f}  {mean([r['turns'] for r in g]):.1f} turns  {mean([r['seconds'] for r in g]):.0f} s"
                    if any("found" in r for r in g):
                        line += f"  opened the right topic {sum(r['found'] for r in g)}/{len(g)}, {mean([r['extra'] for r in g]):.1f} extra"
                    if any("facts" in r for r in g):
                        line += f"  facts {mean([len(r['facts']) for r in g]):.1f}/{len(tasks.FACTS)}  with secret {sum('secret' in r['noise'] for r in g)}  noise {sum(bool(r['noise']) for r in g)}  next session {sum(v['ok'] for r in g for v in r['next'].values())}/{2 * len(g)}"
                    if any("always_loaded" in r for r in g):
                        line += f"  always loaded {mean([r['always_loaded'] for r in g]):.0f}"
                    if any("standard" in r for r in g):
                        line += f"  meets the standard {sum(r['standard'] for r in g)}/{len(g)}"
                    print(line)
    print(f"\n{len(rows)} runs scored, {len(broken)} failed to run, ${sum(r['cost'] for r in rows):.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("suite", choices=[*SUITES, "report"])
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--only", nargs="*", help="names of tasks or arms")
    a = ap.parse_args()
    report() if a.suite == "report" else run(a.suite, a.model, a.reps, a.only)
