# RTL button caption placement

FTL's native `TextButton::OnRender` knows the actual control position and size,
but positions its captions using native font line metrics. CoreText fallback ink
can occupy a different part of that line box. Arabic Start, Rename and Autofire,
and several Hebrew controls, consequently appeared below their button centers.
Other controls were already centered, so a fixed RTL-wide offset was unsuitable.

The supported FTL 1.6.13 function at `0x1000a9c00` is wrapped with a verified
17-byte prologue. The native position is at offsets 8/12 and dimensions at
196/200. During an RTL button render, only its caption draws are deferred. Their
combined visible ink bounds are translated to the actual button center, then
drawn after the original background. Native line spacing, text, horizontal
placement, colors and surrounding GL state are retained. Latin-only A/B/C
captions receive zero shift. Non-RTL locales delegate the original function.
FTL's Jump and Autofire controls also invoke this shared TextButton path.

The RTL profile-deletion caption retains a 120-pixel width budget. The sprite's
full width includes bevel/shadow margins and is not its usable text width.

`Tests/test_native_font_placement.cpp` checks complete-block centering and
unchanged native name placement. `Tests/test_native_fixture_files.py` exercises
failure before, between and after archive, executable, renderer and registry
writes using real temporary files. `Tests/test_native_qa_settings.py` verifies
that any owner locale can seed a disposable QA locale without rewriting other
settings. Owner profile bytes, ACLs and product files are restored independently
by the existing native supervisor. No running game may be taken over.

The capture recipe uses the verified renderer046 configuration, an immutable
compiled candidate and the existing native bridge. It captures all four scenes
for each of ar/fa/he into a new flat PNG directory. Native input/capture helpers
and all later-read Python dependencies are snapshotted before launch. Preserve
earlier failures and outputs; use a new queue/run identity after a material repair.
Compile the capture helper with `swiftc -parse-as-library`: its async `@main`
entry point is incompatible with the default top-level-code compilation mode.

`Scripts/package-runtime-update.py` changes only the runtime payload, its manifest,
bundle build number and resulting signatures inside the verified universal
installer. The original game icon and all translation payload files remain exact.
`App/native-runtime-update.json`, when present, selects that reviewed runtime for
the regular payload factory. Caption-alignment verification and full visual
acceptance are distinct receipt fields: small-glyph uncertainty must never be
silently promoted to a passed screenshot gate.
An incomplete active review receipt blocks release payload generation before any
output writes, rather than silently repackaging the old renderer. Explicit
`--prepare-only` packaging produces a local candidate with publicationReady=false.

Regression: native Start uses its actual 48-pixel control height; a two-line
caption moves as one block; a Latin-only layout caption stays unchanged; a mixed
caption retains its RTL/LTR runs; failure after renderer replacement restores
both prior runtime files. A current owner language other than Russian must not
block an isolated Arabic run. A one-image review packet must produce only its
delivered index, even when the acceptance context describes a four-scene gallery.
