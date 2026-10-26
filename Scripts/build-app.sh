#!/bin/zsh
set -euo pipefail
project_dir="${0:A:h:h}"
cd "$project_dir"
export DEVELOPER_DIR="${DEVELOPER_DIR:-$(xcode-select -p)}"
export CLANG_MODULE_CACHE_PATH="$project_dir/.build-ftl/arm64-apple-macosx/debug/ModuleCache"
export SWIFT_MODULECACHE_PATH="$CLANG_MODULE_CACHE_PATH"
export SWIFTPM_MODULECACHE_OVERRIDE="$CLANG_MODULE_CACHE_PATH"
python3 tools/build_native_locale_patch.py
python3 tools/prepare_installer_payload.py
scratch_root="$project_dir/.build-ftl-release"
for architecture in arm64 x86_64; do
  swift build --build-system native -c release --disable-sandbox \
    --scratch-path "$scratch_root/$architecture" --triple "${architecture}-apple-macosx14.0"
done
app="$project_dir/dist/FTL русский VN Installer.app"
if [[ -e "$app" ]]; then
  print -u2 "Existing app retained; choose a new version before rebuilding."
  exit 1
fi
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
arm_dir="$scratch_root/arm64/arm64-apple-macosx/release"
x86_dir="$scratch_root/x86_64/x86_64-apple-macosx/release"
lipo -create "$arm_dir/FTLTranslationInstaller" "$x86_dir/FTLTranslationInstaller" -output "$app/Contents/MacOS/FTL Translation Installer"
cp -R "$arm_dir/FTLTranslationInstaller_FTLTranslationInstaller.bundle" "$app/Contents/Resources/"
cp App/Info.plist "$app/Contents/Info.plist"
cp App/App.icns "$app/Contents/Resources/App.icns"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
ditto -c -k --sequesterRsrc --keepParent "$app" "$project_dir/dist/FTL-ru-VN-Installer-1.1.0-macOS.zip"
python3 - <<'PY'
from pathlib import Path
import hashlib, json, subprocess
root=Path.cwd();app=root/'dist/FTL русский VN Installer.app';zipfile=root/'dist/FTL-ru-VN-Installer-1.1.0-macOS.zip'
size=sum(p.stat().st_size for p in app.rglob('*') if p.is_file());assert size<=100_000_000
bundle=app/'Contents/Resources/FTLTranslationInstaller_FTLTranslationInstaller.bundle'
source=root/'Sources/FTLTranslationInstaller/Resources'
for rel in ['PackageConfig.json', *[str(p.relative_to(source)) for p in (source/'ModPayload').glob('*') if p.is_file()]]:
 assert (source/rel).read_bytes()==(bundle/rel).read_bytes(),rel
receipt={'app':str(app),'appBytes':size,'architectures':subprocess.check_output(['lipo','-archs',str(app/'Contents/MacOS/FTL Translation Installer')],text=True).strip(), 'zip':str(zipfile),'zipBytes':zipfile.stat().st_size,'zipSha256':hashlib.sha256(zipfile.read_bytes()).hexdigest(),'payloadManifestSha256':hashlib.sha256((bundle/'ModPayload/manifest.json').read_bytes()).hexdigest(),'codesign':'ad-hoc, verified','runtime':'not-run','distribution':'local macOS app; no publication'}
(root/'dist/ftl-installer-build.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(receipt,ensure_ascii=False,indent=2))
PY
