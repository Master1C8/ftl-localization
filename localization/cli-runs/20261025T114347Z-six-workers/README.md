# FTL six-worker text localization run

Owner request: all 21 remaining approved glossary locales, six simultaneous fresh CLI jobs.
The initial six are es-419, ko, tr, zh-TW, th and vi. Queue order and execution pins are in manifest.json.
Each locale has its own author task and a separately assigned independent reviewer after author completion.
Workers and supervisor never mutate Git, source inventories, shared tools, approved glossaries or other locales.
The parent is the sole commit coordinator. Finished text awaits coordinator verification and integration.

Inspect the current actual jobs with:

```sh
python3 tools/run_locale_queue.py localization/cli-runs/20261025T114347Z-six-workers --status
```

state.json records supervisor and child PIDs, accepted launches, outcomes, session IDs and measured completed-turn token usage. events/ retains actual CLI JSONL; stderr/ and last-messages/ retain diagnostic and final output. These runtime logs are ignored by Git but durable within this project. Do not launch another supervisor if state already exists. Reconcile exact job/session/process identity before any retry. A needs-attention result is never automatically retried; preserve successful work and diagnose its actual boundary. A shared dependency change blocks new launches and preserves existing process identities.

Accounting: input includes cached input; output includes reasoning when available. Total is input + output; never add cached input again. Missing completed-turn telemetry is unknown, not zero. The root coordinator's isolated orchestration counters are unavailable; its preparation mixed implementation with dispatch work.

Runtime, fonts, RTL/shaping, visuals, installation and public release remain not-run or excluded under the owner's text-only scope. Static exports do not prove engine support. No game launch or publication is scheduled.
