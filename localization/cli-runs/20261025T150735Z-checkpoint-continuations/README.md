# Checkpoint continuation queue

This queue repairs execution-limit continuation for all 21 remaining FTL text locales. It waits for the original queue to finish and its supervisor to exit, then takes exclusive ownership of the same six CLI slots. No original worker or observer is stopped, restarted or modified. No model calls occur during the waiting phase.

Every job is a fresh CLI session with an explicit locale and bounded context. Existing authored text, immutable snapshots and verified editorial receipts are retained. A partial outcome is requeued only after material authored text or stored audit evidence changes; timestamp-only status/manifest writes do not justify retries. A nonzero exit or no-progress outcome requires diagnosis. Structural scheduling evidence does not establish editorial quality.

The queue dispatches authors, separate independent reviewers and consolidated correction jobs under the same universal audit protocol. It stops at coordinator verification/Git integration; neither worker nor dispatcher mutates Git. Source findings and unresolved wording remain visible and may require coordinator adjudication. Text-only scope, no game launch, no installation, no public release.

`state.json` is the live state. `events/`, `stderr/`, `last-messages/` and `history/` preserve actual jobs and outcomes. Reconcile PID/session identity before any recovery; do not launch a second instance against an existing state.

Focused verification: `python3 tools/check_locale_continuation.py` passed queue-ownership, observer-exit, material-progress and missing-artifact guards. These tests use synthetic local files and mocked process inventory; they launch no CLI/model and prove no translation or gameplay behavior.
