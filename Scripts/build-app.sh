#!/bin/zsh
set -euo pipefail
project_dir="${0:A:h:h}"
cd "$project_dir"
prepare_only=0
regenerate_payload="${FTL_REGENERATE_PAYLOAD:-0}"
[[ "$regenerate_payload" == 0 || "$regenerate_payload" == 1 ]] || exit 2
if [[ $# == 1 && "$1" == --prepare-only ]]; then
  prepare_only=1
elif [[ $# != 0 ]]; then
  print -u2 'Usage: Scripts/build-app.sh [--prepare-only]'
  exit 1
fi
version="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' App/Info.plist)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
output_directory="${FTL_RELEASE_DIR:-$project_dir/dist}"
if (( prepare_only )); then
  build_number="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' App/Info.plist)"
  output_directory="$project_dir/dist/releases/installer-$version-$build_number-candidate"
fi
app="$output_directory/FTL VN Revival Installer $version.app"
archive="$output_directory/FTL-VN-Installer-$version-macOS.zip"
if [[ -e "$app" || -e "$archive" ]]; then
  print -u2 "Existing version retained; choose a new version before rebuilding."
  exit 1
fi
python3 tools/check_ru_settings_layout.py
python3 tools/check_ru_hangar_layout.py
python3 tools/check_ru_ftl_hud.py
python3 tools/check_ru_store_layout.py
export DEVELOPER_DIR="${DEVELOPER_DIR:-$(xcode-select -p)}"
scratch_root="${FTL_SWIFT_SCRATCH_PATH:-$project_dir/.build-ftl-release}"
export CLANG_MODULE_CACHE_PATH="$scratch_root/ModuleCache"
export SWIFT_MODULECACHE_PATH="$CLANG_MODULE_CACHE_PATH"
export SWIFTPM_MODULECACHE_OVERRIDE="$CLANG_MODULE_CACHE_PATH"
if (( prepare_only == 0 )); then
  if [[ "$regenerate_payload" == 1 ]]; then
    python3 tools/prepare_multilingual_installer_payload.py
  else
    # Exact accepted runtime inputs are recovered independently of retired QA
    # trees. Edited/mismatching payloads are preserved and rejected by the helper.
    python3 -B Scripts/restore_archival_inputs.py --input accepted-macos-1.2.2-payload
  fi
else
  # Validate and stage the existing immutable candidate before compiling. The
  # regular payload/release gate remains unchanged and still rejects held QA.
  mkdir -p "$app/Contents/Resources"
  python3 Scripts/copy-pending-candidate-resources.py "$app/Contents/Resources" > "$output_directory/payload-source.json"
fi
for architecture in arm64 x86_64; do
  swift build --build-system native -c release --disable-sandbox \
    --scratch-path "$scratch_root/$architecture" --triple "${architecture}-apple-macosx14.0"
done
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
arm_dir="$scratch_root/arm64/arm64-apple-macosx/release"
x86_dir="$scratch_root/x86_64/x86_64-apple-macosx/release"
lipo -create "$arm_dir/FTLTranslationInstaller" "$x86_dir/FTLTranslationInstaller" -output "$app/Contents/MacOS/FTL Translation Installer"
if (( prepare_only == 0 )); then
  cp -R "$arm_dir/FTLTranslationInstaller_FTLTranslationInstaller.bundle" "$app/Contents/Resources/"
fi
cp App/Info.plist "$app/Contents/Info.plist"
cp App/App.icns "$app/Contents/Resources/App.icns"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/FTL Translation Installer" --check-package
ditto -c -k --sequesterRsrc --keepParent "$app" "$archive"
python3 - "$app" "$archive" "$prepare_only" <<'PY'
from pathlib import Path
import hashlib, json, subprocess, sys
root=Path.cwd();app=Path(sys.argv[1]);zipfile=Path(sys.argv[2]);prepare_only=sys.argv[3]=='1'
size=sum(p.stat().st_size for p in app.rglob('*') if p.is_file());assert size<=100_000_000
bundle=app/'Contents/Resources/FTLTranslationInstaller_FTLTranslationInstaller.bundle'
source=root/'Sources/FTLTranslationInstaller/Resources'
if not prepare_only:
 for rel in ['PackageConfig.json', *[str(p.relative_to(source)) for p in (source/'ModPayload').glob('*') if p.is_file()]]:
  assert (source/rel).read_bytes()==(bundle/rel).read_bytes(),rel
import zipfile as zip_module
with zip_module.ZipFile(zipfile) as zipped:
 for path in app.rglob('*'):
  if path.is_file():assert zipped.read(app.name+'/'+str(path.relative_to(app)))==path.read_bytes()
receipt={'app':str(app),'appBytes':size,'architectures':subprocess.check_output(['lipo','-archs',str(app/'Contents/MacOS/FTL Translation Installer')],text=True).strip(), 'zip':str(zipfile),'zipBytes':zipfile.stat().st_size,'zipSha256':hashlib.sha256(zipfile.read_bytes()).hexdigest(),'payloadManifestSha256':hashlib.sha256((bundle/'ModPayload/manifest.json').read_bytes()).hexdigest(),'codesign':'ad-hoc, verified','runtime':'not-run','distribution':'local macOS app; no publication','publicationReady':False,'prepareOnly':prepare_only,'finalZipReadback':'verified'}
receipt_path=app.parent/'verification.json' if prepare_only else root/'dist/ftl-installer-build.json'
receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(receipt,ensure_ascii=False,indent=2))
PY
