#!/usr/bin/env python3
"""Project memory: create, check, archive and read it. Python standard library only.

  memory.py new <folder> [--lang en|id] [--shared]   start .ai/MEMORY.md, never overwrites
  memory.py check [folder] [--json]                  list what breaks the standard
  memory.py archive [folder]                         keep a dated copy
  memory.py index [--rule]                           print this project's index, for a start hook
  memory.py open [--projects <folder>]               open the reader in the browser

Settings are optional and live in ~/.config/memory-kit/config.json. See the README.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

HOME = Path(os.environ.get("MEMORY_KIT_HOME", Path.home()))
CONFIG = HOME / ".config/memory-kit/config.json"
KIT = Path(__file__).resolve().parent.parent

INDEX_LIMIT = (60, 4000)  # lines, bytes
TOPIC_LIMIT = (50, 6000)
REVIEW_AFTER = 120  # days
SECTIONS = {
    "en": ["Summary", "Now", "Rules", "Read when needed"],
    "id": ["Ringkasan", "Status sekarang", "Aturan", "Baca bila perlu"],
}
KEYS = {"en": ("project", "status", "updated"), "id": ("proyek", "status", "diperbarui")}
STATUS = {"active", "paused", "done", "aktif", "jeda", "selesai"}
OLD = ("archive", "arsip")
SKIP = {
    "node_modules", "target", "vendor", "dist", "build", "graphify-out", "private", "out", "var",
    "venv", "__pycache__", "test-results", "playwright-report", "report",
}
SECRETS = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:ghp|gho|ghs|github_pat|glpat|xox[abpr])[-_][\w-]{16,}|\bsk-[\w-]{20,}"
    r"|\bAKIA[0-9A-Z]{16}\b|\bAIza[\w-]{30,}|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}"
    r"|\b[a-z][a-z0-9+]*://[^\s/:@<>{}$]+:[^\s/@<>{}$]{6,}@"
    r"|(?i:\b(?:password|passwd|kata sandi|secret|token|api[_ -]?key)\b[`*\"']*\s*[:=]\s*[`\"']?(?=[^\s`\"'<>{}$]*\d)[^\s`\"'<>{}$]{8,})")
CODE_PATH = re.compile(r"`((?:[\w.@-]+/)+[\w.@-]+\.[A-Za-z]{1,6})(?::\d+)?`")


def config():
    """Defaults, then whatever the user set."""
    data = {"projects": "", "archive": "", "lang": "", "folders": {}, "editor": "vscode"}
    try:
        data.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except ValueError as e:
        sys.exit(f"{CONFIG} is not valid JSON: {e}")
    except OSError as e:  # never guess: the settings may say that a folder must not be copied elsewhere
        sys.exit(f"Cannot read {CONFIG} ({e.strerror}). Name one project folder, which needs no settings.")
    if not data["projects"]:
        usual = [HOME / p for p in ("Documents/Projects", "Projects", "projects", "code", "dev", "src")]
        data["projects"] = str(next((p for p in usual if p.is_dir()), usual[1]))
    if not data["archive"]:
        para = HOME / "Documents/Archives"
        data["archive"] = str(para / "memory" if para.is_dir() else HOME / ".local/share/memory-kit/archive")
    for k in ("projects", "archive"):
        data[k] = Path(data[k].replace("~", str(HOME), 1)) if data[k].startswith("~") else Path(data[k])
    return data


def read(path):
    return path.read_text(encoding="utf-8", errors="replace")


def today():
    return datetime.date.today().isoformat()


def tokens(path):
    """A rough count: one token is about four bytes."""
    return round(path.stat().st_size / 4) if path.is_file() else 0


def short(path):
    return "~/" + path.relative_to(HOME).as_posix() if HOME in path.parents else str(path)


def mark(path):
    return hashlib.sha1(str(path).encode()).hexdigest()[:12]


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    data = {}
    for line in m.group(1).splitlines():
        k = re.match(r"\s*([\w-]+):\s*(.*)$", line)
        if k:
            data[k.group(1)] = k.group(2).strip().strip("\"'")
    return data, text[m.end():]


def field(data, name):
    """Reads a field in either language."""
    i = KEYS["en"].index(name)
    return data.get(KEYS["en"][i]) or data.get(KEYS["id"][i]) or ""


def section(body, name):
    """The text under one of the four headings, in either language."""
    i = SECTIONS["en"].index(name)
    for lang in SECTIONS:
        m = re.search(rf"^##\s+{re.escape(SECTIONS[lang][i])}\s*$\n(.*?)(?=^##\s|\Z)", body, re.M | re.S)
        if m:
            return m.group(1).strip()
    return ""


def bullets(text):
    return [re.sub(r"\s+", " ", b).strip() for b in re.findall(r"^[-*]\s+(.+?)(?=^[-*]\s|\n\s*\n|\Z)", text + "\n\n", re.M | re.S)]


def links(text, base):
    """Local links as (label, target as written, resolved path)."""
    for label, target in re.findall(r"\[([^\]]*)\]\(([^)#\s]+)[^)]*\)", text):
        if not re.match(r"[a-z]+:", target):
            yield label, target, (base / urllib.parse.unquote(target)).resolve()


def is_project(path):
    return (path / ".git").exists() or (path / ".ai").is_dir()


def projects(conf):
    """Yields (group, folder). A folder without .git or .ai is treated as a group of projects."""
    root = conf["projects"]
    if not root.is_dir():
        return
    for p in sorted(root.iterdir()):
        if not p.is_dir() or p.name.startswith(".") or p.name in SKIP:
            continue
        if is_project(p):
            yield p.name if p.name in conf["folders"] else "", p
        else:
            for q in sorted(p.iterdir()):
                if q.is_dir() and not q.name.startswith(".") and q.name not in SKIP:
                    yield p.name, q


def size_problem(path, limit):
    text = read(path)
    lines, size = text.count("\n"), len(text.encode())
    if lines > limit[0] or size > limit[1]:
        return [("too-big", f"{path.name}: {lines} lines, {size} bytes (limit {limit[0]} and {limit[1]})")]
    return []


def known(root, names):
    """Which of these paths exist somewhere below the project, written from a subfolder."""
    found = set()
    for here, dirs, files in os.walk(root) if names else ():
        dirs[:] = [d for d in dirs if d not in SKIP and d != ".git"]
        for f in files:
            full = "/" + (Path(here) / f).relative_to(root).as_posix()
            found |= {n for n in names if full.endswith("/" + n)}
    return found


def check(root):
    """Returns (fix, review), both lists of (code, detail)."""
    index = root / ".ai/MEMORY.md"
    if not index.is_file():
        return [("missing", ".ai/MEMORY.md")], []
    fix, review = [], []
    data, body = front_matter(read(index))
    for name in KEYS["en"]:
        if not field(data, name):
            fix.append(("no-field", name))
    status, updated = field(data, "status"), field(data, "updated")
    if status and status.lower() not in STATUS:
        fix.append(("bad-status", status))
    if updated:
        try:
            age = (datetime.date.today() - datetime.date.fromisoformat(updated)).days
            if age > REVIEW_AFTER and status.lower() in ("active", "aktif"):
                review.append(("old", updated))
        except ValueError:
            fix.append(("bad-date", updated))
    found = [h.strip() for h in re.findall(r"^##\s+(.+)$", re.sub(r"```.*?```", "", body, flags=re.S), re.M)]
    want = max(SECTIONS.values(), key=lambda s: len(set(s) & set(found)))
    missing = [s for s in want if s not in found]
    fix += [("no-section", s) for s in missing]
    if not missing and found != want:
        fix.append(("order", ", ".join(want)))
    fix += size_problem(index, INDEX_LIMIT)
    linked = set()
    for _, target, path in links(body, index.parent):
        linked.add(path)
        if not path.exists():
            fix.append(("broken-link", target))
    topics = sorted((index.parent / "memory").glob("*.md"))
    for topic in topics:
        if topic.resolve() not in linked:
            fix.append(("not-in-index", topic.name))
        fix += size_problem(topic, TOPIC_LIMIT)
        fix += [("broken-link", f"{topic.name}: {t}") for _, t, p in links(read(topic), topic.parent) if not p.exists()]
    for path in [index, *topics]:
        text = read(path)
        if SECRETS.search(text):
            fix.append(("secret", path.name))
        names = {n for n in CODE_PATH.findall(text) if not (root / n).exists()}
        review += [("gone", f"{path.name}: {n}") for n in sorted(names - known(root, names))]
    return fix, review


def old_folder(root):
    """Keeps using the archive folder a project already has."""
    return next((root / ".ai" / n for n in OLD if (root / ".ai" / n).is_dir()), root / ".ai" / OLD[0])


def free(path):
    """Never overwrites: adds -2, -3 and so on."""
    n, result = 2, path
    while result.exists():
        result = path.with_name(f"{path.stem}-{n}{path.suffix}")
        n += 1
    return result


def memory_files(root):
    base = root / ".ai"
    return [base / "MEMORY.md"] * (base / "MEMORY.md").is_file() + sorted((base / "memory").rglob("*.md"))


def copy_memory(root, to):
    files = memory_files(root)
    for p in files:
        target = to / p.relative_to(root / ".ai")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
    return len(files)


def archive_project(root):
    to = free(old_folder(root) / today())
    return copy_memory(root, to), to


def notes_folder():
    """Notes Claude Code keeps for sessions started in the home folder."""
    return HOME / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(HOME)) / "memory"


def owner_of_note(conf, name):
    """Notes about a folder that must keep its own archive, such as an employer's."""
    for folder, rule in conf["folders"].items():
        if rule.get("archive") == "inside" and rule.get("notes") and name.startswith(rule["notes"]):
            return conf["projects"] / folder
    return None


def archive_all(conf):
    to, count, inside = free(conf["archive"] / today()), 0, {}
    for group, root in projects(conf):
        if conf["folders"].get(root.relative_to(conf["projects"]).parts[0], {}).get("archive") == "inside":
            inside[root] = free(old_folder(root) / today())
            count += copy_memory(root, inside[root])
        else:
            count += copy_memory(root, to / "projects" / root.name)
    for p in sorted(notes_folder().glob("*.md")):
        owner = owner_of_note(conf, p.name)
        target = (inside.get(owner) or free(old_folder(owner) / today()) if owner else to) / "claude" / p.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        count += 1
    return count, to


def new(root, lang, shared):
    index = root / ".ai/MEMORY.md"
    exclude = root / ".git/info/exclude"
    if not shared and (root / ".git").is_dir():
        old = read(exclude) if exclude.is_file() else ""
        if ".ai/" not in old.split():
            exclude.parent.mkdir(exist_ok=True)
            exclude.write_text(old.rstrip("\n") + "\n.ai/\n", encoding="utf-8")
    if index.exists():
        return False
    text = read(KIT / f"templates/MEMORY.{lang}.md").replace("PROJECT", root.name).replace("DATE", today())
    if not (root / "README.md").is_file():
        text = "\n".join(line for line in text.splitlines() if "../README.md" not in line) + "\n"
    index.parent.mkdir(exist_ok=True)
    index.write_text(text, encoding="utf-8")
    return True


def index(here):
    """The nearest index at or above a folder, ready to go into an agent's context."""
    for root in [here, *here.parents]:
        path = root / ".ai/MEMORY.md"
        if path.is_file():
            body = front_matter(read(path))[1].strip()
            return f"Project memory, loaded from {path}. Its links start at {path.parent}.\n\n{body[:8000]}"
        if root == HOME:
            break
    return ""


def language():
    try:
        lang = json.loads(CONFIG.read_text(encoding="utf-8")).get("lang")
    except (OSError, ValueError):
        lang = ""
    lang = lang or os.environ.get("LC_ALL") or os.environ.get("LANG") or "en"
    return "id" if lang.lower().startswith("id") else "en"


def folder(text):
    path = Path(text).expanduser().resolve()
    if not path.is_dir():
        sys.exit(f"No such folder: {path}")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("folder", type=folder)
    p.add_argument("--lang", choices=SECTIONS)
    p.add_argument("--shared", action="store_true", help="let Git track .ai/, for a team")
    p = sub.add_parser("check")
    p.add_argument("folder", type=folder, nargs="?")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("archive")
    p.add_argument("folder", type=folder, nargs="?")
    p = sub.add_parser("index")
    p.add_argument("--rule", action="store_true", help="print the always-on rule first, for agents without a rules file")
    p = sub.add_parser("open")
    p.add_argument("--projects", type=folder, help="folder that holds your projects, remembered for next time")
    args = ap.parse_args()
    if args.cmd == "index":
        rule = KIT.parent.parent / "rules/AGENTS.md"
        parts = [read(rule).strip() if args.rule and rule.is_file() else "", index(Path.cwd())]
        return print("\n\n".join(p for p in parts if p))
    if args.cmd == "new":
        made = new(args.folder, args.lang or language(), args.shared)
        print(("Created " if made else "Already there, not changed: ") + short(args.folder / ".ai/MEMORY.md"))
    elif args.cmd == "check":
        result = []
        for root in [args.folder] if args.folder else [r for _, r in projects(config())]:
            fix, review = check(root)
            result.append({"project": short(root), "tokens": tokens(root / ".ai/MEMORY.md"), "fix": fix, "review": review})
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for r in result:
                print(f"{'fix' if r['fix'] else 'ok':4}{r['tokens']:6} tokens  {r['project']}")
                for kind in ("fix", "review"):
                    for code, detail in r[kind]:
                        print(f"      {kind}: {code}: {detail}")
        sys.exit(1 if any(r["fix"] for r in result) else 0)
    elif args.cmd == "archive":
        count, to = archive_project(args.folder) if args.folder else archive_all(config())
        print(f"{count} files copied to {short(to)}")
    else:
        if args.projects:
            CONFIG.parent.mkdir(parents=True, exist_ok=True)
            saved = json.loads(read(CONFIG)) if CONFIG.is_file() else {}
            CONFIG.write_text(json.dumps({**saved, "projects": str(args.projects)}, indent=2) + "\n", encoding="utf-8")
        import reader
        reader.open_page()


if __name__ == "__main__":
    main()
