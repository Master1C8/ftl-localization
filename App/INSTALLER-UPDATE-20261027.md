# Multilingual installer update

The macOS 1.2.1 app packages Russian VN and the 21 accepted additional locales.
The existing 10 official language entries remain available. Its schema-2 payload
reconstructs the exact accepted native archive, signed executable, renderer and
registry recorded in `native/verification.json`. Game image members are unchanged.

The first SIL stage retains the Russian payload and original archive-index append
order. The second applies the accepted multilingual text tables in their recorded
append order. These orders are part of the complete-archive digest, not merely a
member-equivalence check. The factory consumes the frozen accepted native QA
artifacts under `dist/validation/multilingual-integration-20261026` and the verified
generated Russian payload; it does not author translations or silently rebuild a
different renderer.

The original installer identity and backup ownership are retained for upgrades.
Schema-3 receipts add two runtime companions to the existing prepared/installed
protocol. Individual replacements are atomic; the four-file update is not one
filesystem transaction. Failure between runtime writes rolls back only unchanged
task-owned replacements to the invocation's initial state. Unknown files and
external changes are preserved. A prepared partial runtime can continue safely.

Validation: 10 Swift checks include failure between runtime writes, exact repeat
without rewriting installed components, unknown runtime rejection and continuation
from a prepared partial state. Delivered app CLI checks cover both a clean fixture
and an upgrade from the delivered 1.1.4 installer. Both produce the four exact
accepted component hashes; original backups and the owner's five profile files
remain unchanged. These fixtures never launch a game. Native rendering acceptance
comes from the separately pinned 84 original frames, not from installer tests.

The universal macOS app is ad-hoc signed and verified, 28,066,249 bytes. ZIP:
`dist/FTL-VN-Installer-1.2.1-macOS.zip`, 5,779,732 bytes, SHA-256
`52c6be7af5b31f91137510e42db06b5cdf192904c390b0bf371cbc7c955fcf57`.
Production attachment was verified through the project CLI. This operation
preserved the latest draft/publication and visibility state; it did not deploy.

Windows 1.6.14 uses a separate i386 ABI and bitmap-font renderer. Its previous
Russian package must not be relabeled multilingual. The owner approved a separate
Uniscribe/GDI adapter port. Current probe artifacts, game/profile restoration and
the separate hosted-image review remain under
`dist/validation/installer-site-update-20261027`; their unfinished gates are not
macOS rendering acceptance or Windows release acceptance.

The icon update keeps release version 1.2.1 and advances the internal bundle build
to 10202. `App/App.icns` is the exact original FTL macOS game icon. The regular
build recipe already consumes that file. For this branding-only release, use
`Scripts/repackage-app-icon.py` with the verified original 1.2.1 ZIP and a new
output directory; it preserves all payload files and verifies that executable
code is unchanged after stripping signatures from inspection copies. It checks
the signed app, package self-check, every final ZIP member and the size limit.
Only the icon, bundle build metadata and resulting signatures may differ.
`App/icon-update-20261027.json` records the source and resulting archive hashes.
Regression: a changed translation resource or executable code must reject the
repackage; an icon replacement plus increasing build number must preserve the
19-member payload and verify after final ZIP read-back. This does not establish
new game-rendering acceptance.
