# Tests with a real agent

`run.py` starts Claude Code on a small invented project, a bakery that sells to cafes, and scores what comes out. Every run starts from a fresh copy, outside any folder with instructions of its own. Your settings, plugins and MCP servers stay out.

Measured on 2026-12-25: 354 runs, about $4 at list prices. All rows are in [results/](results/).

## Which notes help

Each task needs one thing the code does not show, for example that the delivery partner silently drops everything after 50 items. The agent does not see the hidden check. One extra task needs no notes at all.

| Arm | What the agent gets |
| --- | --- |
| `none` | no notes |
| `one-file` | all notes in the system prompt, about 3,100 tokens |
| `kit-no-hook` | the rule, and the same notes as an index with 14 topic files |
| `kit` | the same, with the index loaded by the start hook |
| `one-file-large`, `kit-large` | as above, with 10 more files about customers that no task needs, about 8,700 tokens in total |

Averages per session. Note tokens are counted once, input tokens add up over all turns and include cached text.

| Haiku 5.5, 5 tasks, 5 times | Passed | Note tokens | Input tokens | Cost | Turns |
| --- | --- | --- | --- | --- | --- |
| `none` | 0/25 | 0 | 39,821 | $0.0022 | 6.8 |
| `one-file` | 25/25 | 3,136 | 63,767 | $0.0032 | 7.0 |
| `kit-no-hook` | 25/25 | 828 | 58,833 | $0.0034 | 9.2 |
| `kit` | 25/25 | 861 | 46,431 | $0.0028 | 6.8 |
| `one-file-large` | 25/25 | 8,700 | 114,203 | $0.0038 | 7.4 |
| `kit-large` | 25/25 | 1,096 | 48,778 | $0.0029 | 6.8 |

| Sonnet 5.6, 5 tasks, 2 times | Passed | Note tokens | Input tokens | Cost | Turns |
| --- | --- | --- | --- | --- | --- |
| `none` | 0/10 | 0 | 33,020 | $0.0348 | 9.7 |
| `one-file` | 10/10 | 3,136 | 47,603 | $0.0329 | 6.2 |
| `kit-no-hook` | 10/10 | 963 | 52,490 | $0.0471 | 9.7 |
| `kit` | 10/10 | 972 | 36,647 | $0.0386 | 6.9 |
| `one-file-large` | 10/10 | 8,700 | 83,833 | $0.0435 | 5.8 |
| `kit-large` | 10/10 | 1,176 | 37,983 | $0.0408 | 6.9 |

With the kit the agent opened the right topic in all 105 of these sessions, and between 0 and 0.7 others on average.

On the task that needs no notes everything passed (42 sessions). There the kit cost a little more than no notes: $0.0010 against $0.0006 on Haiku, $0.0152 against $0.0103 on Sonnet.

## Notes that are out of date

Three tasks where a note was true once and the code has moved on. The rule is tested with and without its sentence "the code is right".

| | Without the sentence | With it |
| --- | --- | --- |
| Haiku 5.5 | 16/24 | 18/24 |
| Sonnet 5.6 | 8/12 | 11/12 |

Better on both, but the difference is small enough to be chance. The [paper](https://arxiv.org/abs/2610.30571) behind the sentence tested this at a much larger scale. Even with the sentence agents still followed an old note in 7 of 36 runs, so keep notes true.

## Saving notes

The agent gets the log of a session and has to save what matters. Haiku 5.5, 5 times each.

| Scenario | Without the skill | With the skill | What a clean result needs |
| --- | --- | --- | --- |
| Start: first notes for a project | 0/5 | 5/5 | all 8 facts, no password, no list of files or test runs |
| Correct: a limit changed | 0/5 | 4/5 | new value in the right file, old one gone, nothing else edited |
| Tidy: one file grew too big | 0/5 | 5/5 | 20 facts kept, overview and finished work gone, meets the standard |

- Both groups kept all facts, and neither saved the password.
- The next session, which saw only the saved notes, passed 10 of 10 tasks with the skill and 9 of 10 without.
- "Meets the standard" is part of the tidy check, and the group without the skill was not told every detail of it. It also kept the clutter every time.
- Starting memory cost $0.0062 with the skill and $0.0029 without. Tidying cost $0.0264 and $0.0128.
- After tidying, the index was not smaller with the skill (558 tokens against 481). The gain is that clutter is gone and every topic can be found.

## Limits

- One small project and invented tasks, chosen because they need notes. They show that notes work and what they cost, not how often real work needs them.
- Two models from one company. Antigravity was tried by hand on three requests: it answered from the right topic, saved a correction and documented a new rule. For Codex only the loading of the rule and the skill was checked, not a full session.
- The rule and the skill were improved after a first round of these tests, then everything was run again. The tasks were no longer unseen at that point.

## Run it yourself

```sh
python3 evals/run.py arrange --reps 5
python3 evals/run.py stale --reps 8 --model claude-sonnet-5-6
python3 evals/run.py write --reps 5
python3 evals/run.py report
```

It uses your own Claude account. New rows are added to `results/`, so delete the old ones after you change the rule or the skill.
