# Memory Kit

Project memory that a coding agent can load cheaply. A small index is read in every session. Details sit in one file per topic and are opened only when the task needs them. Works with Claude Code, Antigravity, Codex and any agent that reads `AGENTS.md`.

![The reader, showing five example projects with the part of each memory that is always read](assets/home.png)

## What you get

- **A rule** of about 180 tokens that is always loaded: where memory is, how little to read, and that the code wins when a note is out of date. [rules/AGENTS.md](rules/AGENTS.md)
- **A skill** that is loaded only when something is saved, tidied or checked. It says what deserves a note, where it goes, and how to write it. [SKILL.md](skills/memory-kit/SKILL.md)
- **A checker** for size, broken links, missing sections, secrets and files that no longer exist.
- **A reader** for people: every project's memory, docs, diagrams and code maps in the browser, with search. It runs only on your computer.

Python 3.9 or newer is the only requirement. Nothing to install with pip or npm.

## The format

```text
your-project/
├── docs/              how things work, for people and agents
└── .ai/
    ├── MEMORY.md      index: at most 60 lines and 4 KB (about 1,000 tokens)
    ├── memory/        one topic per file: at most 50 lines and 6 KB
    └── archive/       old versions, never read by agents
```

The index always has the same four parts: Summary, Now, Rules, and Read when needed. The last one is a table from task to file:

```markdown
| When working on | Read |
| --- | --- |
| Refunds, approvals | [refunds](memory/refunds.md) |
| Releasing, the server | [deploy](memory/deploy.md) |
```

Indonesian headings work too (`Ringkasan`, `Status sekarang`, `Aturan`, `Baca bila perlu`).

## Install

### Claude Code

```text
/plugin marketplace add rivaldigunawanyusuf/memory-kit
/plugin install memory-kit@memory-kit
```

The plugin brings the skill and a start hook. The hook puts the rule and the index of the current project into the session, so the agent does not spend a turn on reading it.

### Antigravity

```sh
git clone https://github.com/rivaldigunawanyusuf/memory-kit ~/memory-kit
mkdir -p ~/.gemini/config/plugins && ln -s ~/memory-kit ~/.gemini/config/plugins/memory-kit
```

To let the CLI run the checker without asking, add `command(python3 ~/memory-kit/skills/memory-kit/scripts/memory.py)` with the full path to `permissions.allow` in `~/.gemini/antigravity-cli/settings.json`.

### Codex

```sh
git clone https://github.com/rivaldigunawanyusuf/memory-kit ~/memory-kit
mkdir -p ~/.agents/skills ~/.codex && ln -s ~/memory-kit/skills/memory-kit ~/.agents/skills/memory-kit
cat ~/memory-kit/rules/AGENTS.md >> ~/.codex/AGENTS.md
```

Copy the rule as shown. Codex does not document support for `@file` lines in `AGENTS.md`. To load the index at the start as well, add this to `~/.codex/hooks.json` and approve it once with `/hooks`:

```json
{"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "python3 ~/memory-kit/skills/memory-kit/scripts/memory.py index"}]}]}}
```

### Another agent

Copy [rules/AGENTS.md](rules/AGENTS.md) into its instructions file and [skills/memory-kit](skills/memory-kit) into its skills folder.

## Use

Work as usual. When you correct the agent or settle something the code cannot show, it saves that. You can also ask:

- "Start memory for this project"
- "Remember this: exports use a semicolon"
- "Tidy the memory, it grew too big"
- "Open the documentation"

The same from a terminal, where `S` is `skills/memory-kit/scripts`:

```sh
python3 S/memory.py new ~/code/shop      # start, never overwrites
python3 S/memory.py check                # every project, or name one
python3 S/memory.py archive              # keep a dated copy
python3 S/memory.py open                 # the reader
```

`new` keeps `.ai/` out of Git, because notes often hold things that should not be public. Add `--shared` if a team should have them.

## The reader

| | |
| --- | --- |
| ![A project page: what agents always read, and what they read only when needed](assets/project.png) | ![A document with a diagram, in dark colours](assets/document-dark.png) |

The strip on a project page shows what an agent pays for: the solid part is the index, read every time. The pale parts are read only when needed.

The reader listens on `127.0.0.1` only, asks for a key that changes at every start, and stops after 45 minutes without use. It needs no internet. Press `Cmd K` or `Ctrl K` to search. Interface in English and Indonesian.

## Does it work?

Tested with Claude Code on an invented project with hidden checks. Each task needs something the code does not show, such as a limit of a partner's API.

| Notes given to the agent | Haiku 5.5 passed | input tokens | cost | Sonnet 5.6 passed | input tokens | cost |
| --- | --- | --- | --- | --- | --- | --- |
| None | 0 of 25 | 39,800 | $0.0022 | 0 of 10 | 33,000 | $0.035 |
| All in one file, 3,100 tokens | 25 of 25 | 63,800 | $0.0032 | 10 of 10 | 47,600 | $0.033 |
| **Memory Kit, same notes** | 25 of 25 | 46,400 | $0.0028 | 10 of 10 | 36,600 | $0.039 |
| All in one file, 8,700 tokens | 25 of 25 | 114,200 | $0.0038 | 10 of 10 | 83,800 | $0.044 |
| **Memory Kit, same notes** | 25 of 25 | 48,800 | $0.0029 | 10 of 10 | 38,000 | $0.041 |

Saving notes, Haiku 5.5, 15 sessions each with and without the skill: 14 results were clean with it, 0 without it. Both groups kept every fact. Without the skill the agent also saved file lists and finished work, or edited files that had nothing to do with the correction. The skill takes more steps, so starting or tidying memory costs about twice as much.

What this does and does not show:

- **Notes matter most.** Where they are kept does not change whether these tasks pass, only how much the agent reads.
- **The saving grows with your notes.** Input fell by about a quarter with small notes and by more than half with larger ones.
- **Fewer tokens is not always cheaper.** With small notes, Sonnet cost 17% more with the kit, because text that repeats in every turn is cached and cheap, and opening a file is an extra step. If all your notes fit in 3,000 tokens, one file is fine.
- **Use the start hook.** Without it the agent spends extra turns on finding the index, and the kit costs more than one file on both models.
- One small project, two models from one company. Antigravity and Codex were only tried by hand.

Method, all numbers and how to repeat it: [evals/README.md](evals/README.md).

## Settings

Optional, in `~/.config/memory-kit/config.json`:

```json
{
  "projects": "~/code",
  "archive": "~/Archive/memory",
  "lang": "en",
  "editor": "vscode",
  "folders": {
    "employer": { "archive": "inside", "notes": "employer" },
    "big-app": { "only": ["docs", ".ai", "README.md"] }
  }
}
```

- `projects`: the folder that holds your projects, directly or in groups.
- `folders`: exceptions by folder. `"archive": "inside"` keeps the archive of that folder in the folder itself, for work that must not be copied elsewhere. `notes` does the same for Claude's own notes whose file name starts with that word. `only` limits what the reader shows.

An index is instructions for your agent. Read it before you work in a repository from somebody else, as you would with `AGENTS.md`.

## Where the ideas come from

- [brainmaxxing](https://github.com/poteto/brainmaxxing) by poteto: an index of links, one topic per file, and a test for what deserves a note.
- [Claude Code: memory](https://code.claude.com/docs/en/memory): long instruction files use up context and are followed less well.
- [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988): context files raise cost by more than 20% on average, overviews of the repository do not help, unusual rules do.
- [Stale Instruction Files Override the Code](https://arxiv.org/abs/2610.30571): agents follow outdated notes, and one sentence largely prevents it. That sentence is in the rule.
- [getsentry/skills](https://github.com/getsentry/skills): keep `AGENTS.md` short, with a table from need to file.

## Licence

[MIT](LICENSE). The reader includes marked, DOMPurify, Mermaid, vis-network and two fonts under [their own licences](skills/memory-kit/reader/lib/README.md).
