---
name: memory-kit
description: Write and maintain project memory that any coding agent can load cheaply - a small index in .ai/MEMORY.md plus one file per topic, read only when needed. Use to start memory for a project, save a decision, correction or gotcha ("remember this", "ingat ini", "catat", "dokumentasikan", "simpan ke memory"), tidy or shrink notes that grew too big ("rapikan memory"), check them, archive them, or open memory and docs in the browser reader ("buka dokumentasi"). Not for a public README or a product manual.
license: MIT
---

# Memory Kit

Good memory is small, true and found at the right moment. An agent pays for the index in every session, so each line there must earn its place.

`S` below is this skill's folder. Run the script, do not read it. It needs only Python 3.9 or newer.

## Save something

**1. Decide whether to save it.** Save it only if at least one is true:

- An agent would get it wrong without the note.
- It keeps coming up.
- Getting it wrong is costly.

Do not save:

- What the code, README or Git history already shows: file lists, overviews of the repository, how a function works, what was done today.
- Secrets or personal data: passwords, tokens, keys, customer records. Write where the secret is kept instead.
- Guesses. If it matters but is not settled, write that it is not settled and who can answer.
- That something is finished, went well, or stays as it is.

Before you write about the code, look at the code.

If a test, lint rule or type can enforce it, prefer that over a note.

**2. Look for an existing home.** Read `.ai/MEMORY.md`. If a file already covers the topic, change that line instead of adding a second one. Replace the old value. Keep it only when old data still uses it.

**3. Put it where it costs least.**

| What it is | Where |
| --- | --- |
| Applies whatever the task is, and is easy to break | A line under Rules in the index |
| Still open: in progress, or waiting for an answer | A line under Now in the index. Remove it when done |
| Matters only for one kind of work | `.ai/memory/<topic>.md`, with a row in the index |
| Explains how something works, for people too | `docs/`, with a row in the index |

One fact has one place. What stands in a topic file does not also go under Rules or Now, the row in the table is enough.

**4. Write it so it can be used cold.** The next reader has none of this conversation.

- One bullet, one fact. Say what to do, then why, then the date if it can change.
- Use exact names, values and full dates (2026-12-25), never "yesterday" or "the new one".
- Keep the reason of a decision, so nobody reopens it by accident.

| Weak | Strong |
| --- | --- |
| Be careful with the partner API | Send at most 50 items per request to the partner API. It drops the rest without an error (seen 2026-11-03). |
| We talked about CSV | Exports use `;` and a decimal comma, because the accountant's Excel is set to Indonesian. Decided 2026-10-12. |

**5. Update the index.** Set the date. In the table, name the *task* in the words a request would use ("Refunds, cancelled orders"), because the agent chooses files by that text alone.

**6. Check.**

```sh
python3 S/scripts/memory.py check <project folder>
```

Fix everything it lists under `fix`. Look at each `review` item and decide.

## Start memory for a project

```sh
python3 S/scripts/memory.py new <project folder> --lang en          # or id, for Indonesian headings
```

It never overwrites, and keeps `.ai/` out of Git unless you add `--shared`. Then fill the four sections from what the user told you and what you verified in the project. Few true lines beat a full page. Leave out what you do not know.

Keep the four headings and their order. Write in the language the user works in.

## Shape and limits

```text
.ai/
├── MEMORY.md      index: at most 60 lines and 4 KB (about 1,000 tokens)
├── memory/        one topic per file: at most 50 lines and 6 KB
└── archive/       old versions, never read by agents
```

A topic file has a title and bullets, no introduction. File names are the topic: `deploy.md`, `refunds.md`.

## Tidy memory that grew too big

1. Save a copy: `python3 S/scripts/memory.py archive <project folder>`.
2. Delete what fails step 1 above, what the code now shows, and what is finished.
3. Check the rest against the code. Where they differ, the code is right.
4. Move everything that serves one kind of work into a topic file and add its row. Write each file once, in full.
5. Run `check`, then tell the user what you removed.

## Other commands

- `memory.py check` without a folder checks every project.
- `memory.py archive` without a folder copies all memory to the archive folder.
- `memory.py open` opens the reader in the browser, for people. Agents read the files directly.
