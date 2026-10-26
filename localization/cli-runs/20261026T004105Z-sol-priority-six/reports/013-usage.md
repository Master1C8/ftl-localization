# Background CLI outcome and usage report 013

Model/reasoning for all rows: gpt-6.1-sol / high. Terminal dispatcher status is not acceptance. Exact sessions and event paths are in the JSON record.

| Task | Outcome | Input | Cached input | Output | Total |
|---|---|---:|---:|---:|---:|
| review-sw-priority-003 | partial-progress-saved | 27,160,079 | 26,799,104 | 45,845 | 27,205,924 |
| review-he-priority-002 | review-finished-integration-pending | 18,658,517 | 18,290,944 | 32,047 | 18,690,564 |
| review-hi-priority-006 | partial-progress-saved | 15,487,252 | 15,192,832 | 28,891 | 15,516,143 |
| repair-fil-priority-005 | needs-attention | unknown | unknown | unknown | unknown |
| repair-sw-priority-004 | author-finished | 4,714,657 | 4,578,560 | 30,596 | 4,745,253 |
| repair-hi-priority-007 | author-finished | 9,519,566 | 9,332,096 | 40,075 | 9,559,641 |
| review-sw-priority-005 | review-finished-integration-pending | 23,387,281 | 23,023,104 | 31,782 | 23,419,063 |
| review-hi-priority-008 | partial-progress-saved | 12,804,448 | 12,240,896 | 28,593 | 12,833,041 |

Measured worker subtotal: {'input_tokens': 111731800, 'cached_input_tokens': 109457536, 'output_tokens': 237829, 'total_tokens': 111969629}. Unknown usage: 1 sessions.

Coordinator mixed subtotal: {'input_tokens': 21059030, 'cached_input_tokens': 20914944, 'output_tokens': 110509, 'total_tokens': 21169539}. Baseline 2026-10-26T02:30:08.640Z; cutoff 2026-10-26T03:29:30.834Z. Exact orchestration-only usage is unavailable.

Distinct terminal sessions newly observed; completed-turn measurements only, not financial charges. Cached input is part of input. Unrelated background outcomes do not imply Russian/Windows visual acceptance. No new agent was launched for the Windows installer task.

Reporting tail and platform overhead remain unmeasured. No descendant agents were launched for the Windows task.
