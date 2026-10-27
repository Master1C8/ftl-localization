# Bounded native screenshot review

The coordinator verifies capture/restoration and freezes the exact build, locale,
scene, dimensions, source-backed exceptions and file hashes before review. This
is native screenshot QA, with no upload or release claim. Game textures and saved
PNG files must remain byte-exact. Do not change translations during this review.

Review only the assigned packet in a fresh owner-authorized `gpt-6.1-sol/high`
context with no inherited conversation. Never use Astra, nested agents, Git,
game/UI actions, network requests or another model. Verify the actual selected
model/effort from your own session metadata before visual judgment. Parent has
read the project and mandatory SiteForMods prerequisites; applicable project
instructions still bind the assignment. Write only the assigned result and
optional inspection metadata in its assigned review folder.

Read the assigned packet, its locale's `expected-ui.json`, the parent
`acceptance-context.json`, and the installed screenshot-review skill's
`references/BOUNDED-REVIEW.md` and `references/REVIEW.md`. Do not load another
locale, historical audit or the full text corpus. Each packet is at most two
originals and2MiB estimated encoded image bytes. It is also the cumulative image
budget of that reviewing context.

Open every assigned full1280×720 original individually using `view_image` with
`detail: original`. Inspect the entire frame and every visible text surface:
layout, borders, overlap, wrapping, clipping, glyphs/marks, spacing, readability,
content, unexpected fallback/markup and non-game contamination. Apply all RTL
checks to every Arabic, Persian and Hebrew frame, including Latin names/FTL,
Roman tiers, digits/counters, punctuation, joining, paragraph alignment and edges.
Never infer a pass from technical capture, coverage or another image.

The pinned acceptance context explains preserved English image labels and proper
names. Those exceptions do not waive unreadability or clipped text. The native
50px crew-name algorithm intentionally uses complete-grapheme abbreviations and
a period. Paused instructions combine `paused_text` with `keycap_space`; inspect
the actual composed string, rather than flagging the macro expansion as invented.

If a packet contains only one original, one additional native-pixel ROI may be
inspected within the same two-image/2MiB budget. It must be emitted directly from
memory, retain exact source pixels and ICC, and never be saved as an image file,
resized, annotated or retouched. Use Node REPL's documented image-emission API
with a child process that returns the in-memory PNG bytes when needed. Large
base64 shell stdout can truncate and must not be used as image transport. Record
source/ROI hashes, bounds, dimensions, encoded sizes and the no-image-write
boundary. Never reopen the original for a third image input. A two-original
packet leaves no ROI image slot; unresolved detail needs a fresh affected cycle.

Immediately save the assigned result in the skill's standard schema:
`packetSha256`, and `images` containing each copied packet `review` row with
actual observations, findings, checks, attribution and timezone-qualified time.
Checks are layout, glyphs, content, contamination and rtl. Use `needs-review` for
uncertainty and concrete findings for every failed/uncertain check. Do not apply
the ledger; one coordinator imports results. Finish the context after its packet.

Report the outcome and measured own input, cached input, output and total tokens
with a cutoff. Cached input is a subset of input; reasoning is a subset of output.
Use unknown for unavailable telemetry and identify the unmeasured reporting tail.
Do not count parent orchestration or previous unrelated sessions as your usage.
