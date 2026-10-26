# Background CLI outcome and usage report 012

All listed jobs use gpt-6.1-sol / high. Terminal status is the dispatcher observation, not a claim of accepted localization. Session identity and exact event paths are in the JSON record.

| Task | Outcome | Input | Cached input | Output | Total |
|---|---|---:|---:|---:|---:|
| author-bg-008 | partial-progress-saved | 22,624,422 | 22,193,664 | 48,553 | 22,672,975 |
| author-hi-009 | author-finished | 8,123,611 | 7,935,360 | 44,228 | 8,167,839 |
| review-sr-009 | partial-progress-saved | 10,892,913 | 10,600,576 | 34,669 | 10,927,582 |
| author-el-009 | author-finished | 8,356,424 | 8,163,328 | 35,750 | 8,392,174 |
| author-hu-priority-001 (adopted) | partial-progress-saved | 15,172,729 | 14,576,384 | 69,336 | 15,242,065 |
| review-ro-priority-001 | partial-progress-saved | 12,599,509 | 12,299,904 | 28,905 | 12,628,414 |
| review-hi-priority-001 | partial-progress-saved | 16,525,566 | 16,245,632 | 45,641 | 16,571,207 |
| author-bg-priority-001 | author-finished | 1,485,339 | 1,384,192 | 10,792 | 1,496,131 |
| review-sr-priority-001 | review-finished-integration-pending | 14,557,701 | 14,210,688 | 22,657 | 14,580,358 |
| review-el-priority-001 | partial-progress-saved | 15,798,053 | 15,474,176 | 42,284 | 15,840,337 |
| review-bg-priority-002 | partial-progress-saved | 21,733,182 | 21,275,008 | 38,921 | 21,772,103 |
| review-ro-priority-002 | partial-progress-saved | 12,796,259 | 12,463,616 | 21,973 | 12,818,232 |
| author-hu-priority-001 | partial-progress-saved | 13,194,848 | 12,950,656 | 53,211 | 13,248,059 |
| repair-ro-priority-003 | author-finished | 4,531,912 | 4,388,352 | 28,983 | 4,560,895 |
| review-id-priority-001 | partial-progress-saved | 17,284,943 | 16,875,776 | 28,592 | 17,313,535 |
| review-hi-priority-002 | partial-progress-saved | 19,188,057 | 18,902,912 | 36,283 | 19,224,340 |
| review-el-priority-002 | partial-progress-saved | 19,910,615 | 19,505,792 | 30,278 | 19,940,893 |
| review-ro-priority-004 | partial-progress-saved | 10,362,327 | 10,047,360 | 27,208 | 10,389,535 |
| repair-bg-priority-003 | author-finished | 4,049,839 | 3,931,264 | 19,743 | 4,069,582 |
| author-hu-priority-002 | partial-progress-saved | 17,410,151 | 17,122,560 | 76,608 | 17,486,759 |
| review-id-priority-002 | needs-attention | 709,124 | 625,664 | 3,641 | 712,765 |
| review-fil-priority-001 | partial-progress-saved | 7,425,466 | 7,169,920 | 26,377 | 7,451,843 |
| review-bg-priority-004 | review-finished-integration-pending | 17,534,170 | 17,154,944 | 25,386 | 17,559,556 |
| review-hi-priority-003 | partial-progress-saved | 9,405,125 | 9,181,184 | 27,656 | 9,432,781 |
| repair-el-priority-003 | author-finished | 9,716,154 | 9,528,576 | 39,674 | 9,755,828 |
| review-ro-priority-005 | partial-progress-saved | 10,621,050 | 10,366,464 | 22,339 | 10,643,389 |
| review-fil-priority-002 | partial-progress-saved | 10,559,914 | 10,285,696 | 23,924 | 10,583,838 |
| author-sw-priority-001 | author-finished | 1,411,786 | 1,337,600 | 9,714 | 1,421,500 |
| repair-ro-priority-006 | author-finished | 3,615,577 | 3,499,136 | 22,223 | 3,637,800 |
| review-sw-priority-002 | partial-progress-saved | 10,565,594 | 10,284,160 | 31,137 | 10,596,731 |
| review-el-priority-004 | needs-attention | unknown | unknown | unknown | unknown |
| repair-hi-priority-004 | author-finished | 6,803,189 | 6,662,272 | 45,975 | 6,849,164 |
| review-ro-priority-007 | review-finished-integration-pending | 12,986,571 | 12,688,640 | 26,301 | 13,012,872 |
| author-hu-priority-003 | needs-attention | unknown | unknown | unknown | unknown |
| repair-fil-priority-003 | author-finished | 5,360,742 | 5,216,384 | 29,254 | 5,389,996 |
| repair-he-priority-001 | author-finished | 4,164,649 | 4,029,056 | 29,242 | 4,193,891 |
| review-fil-priority-004 | partial-progress-saved | 14,336,878 | 13,953,280 | 26,201 | 14,363,079 |
| review-hi-priority-005 | partial-progress-saved | 15,553,757 | 15,232,256 | 32,625 | 15,586,382 |

Measured worker subtotal: {'input_tokens': 407368146, 'cached_input_tokens': 397762432, 'output_tokens': 1166284, 'total_tokens': 408534430}. Unknown-usage sessions: 2.

Coordinator mixed subtotal: {'input_tokens': 48397373, 'cached_input_tokens': 47715712, 'output_tokens': 182051, 'total_tokens': 48579424}. Baseline 2026-10-26T00:42:30.319Z; cutoff 2026-10-26T02:30:08.640Z. Includes unrelated installer/Russian review work; exact orchestration attribution unavailable.

Distinct terminal CLI sessions not previously reported; completed-turn telemetry only. Failed sessions with no final usage are unknown, never zero. Active jobs excluded. Cache is a subset of input; total=input+output. No descendants launched by this review.

The reporting tail and platform overhead remain unmeasured. Token counts are not monetary charges.
