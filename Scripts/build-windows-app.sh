#!/bin/zsh
set -euo pipefail
project_dir="${0:A:h:h}"
cd "$project_dir"
if [[ "$#" != 2 || "$1" != "--native-build" ]]; then
  echo "Usage: Scripts/build-windows-app.sh --native-build <frozen Windows build directory>" >&2
  echo "Creates a candidate archive; runtime acceptance and delivery are separate." >&2
  exit 2
fi
native_build="${2:A}"
compiler="${WINDOWS_CC:-/opt/homebrew/bin/x86_64-w64-mingw32-gcc}"
windres="${WINDOWS_WINDRES:-/opt/homebrew/bin/x86_64-w64-mingw32-windres}"
for tool in "$compiler" "$windres" /opt/homebrew/bin/magick /usr/bin/sips /usr/bin/zip /usr/bin/unzip; do
  [[ -x "$tool" ]] || { echo "Required build tool is missing: $tool" >&2; exit 1; }
done
version="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' App/Info.plist)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
parts=("${(@s:.:)version}")
mkdir -p dist/windows-builds
work="$(mktemp -d "$project_dir/dist/windows-builds/build.XXXXXX")"
python3 tools/windows_release_provenance.py "$work/vnrevival-release.json"
python3 tools/prepare_windows_multilingual_installer.py --build "$native_build" --output "$work/candidate"
stage="$work/FTL-VN-Installer-$version-Windows"
mkdir -p "$stage/Resources"
cp -R "$work/candidate/Resources/ModPayload" "$stage/Resources/ModPayload"
cp "$work/candidate/FTLInstallerCore.exe" "$stage/Resources/FTLInstallerCore.exe"
cp -R "$work/candidate/ThirdParty" "$stage/ThirdParty"
cp Windows/README.txt "$stage/README.txt"
/usr/bin/sips -s format png App/App.icns --out "$work/App.png" >/dev/null
/opt/homebrew/bin/magick "$work/App.png" -define icon:auto-resize=256,128,64,48,32,16 "$work/App.ico"
cp Windows/Installer.{manifest,rc} "$work/"
cp Windows/FTLTranslationInstaller.c "$work/FTLTranslationInstaller.c"
(
  cd "$work"
  "$windres" -DVERSION_MAJOR="${parts[1]}" -DVERSION_MINOR="${parts[2]}" -DVERSION_PATCH="${parts[3]}" \
    -DVERSION_TEXT="\\\"$version\\\"" Installer.rc -O coff -o InstallerResources.o
)
"$compiler" -std=c11 -O2 -Wall -Wextra -Werror -static -municode -mwindows -finput-charset=UTF-8 \
  "$work/FTLTranslationInstaller.c" "$work/InstallerResources.o" \
  -o "$stage/FTL VN Revival Installer.exe" -lcomctl32 -lshell32 -lole32 -luuid
(
  cd "$work"
  /usr/bin/zip -qrX "FTL-VN-Installer-$version-Windows.zip" "${stage:t}" vnrevival-release.json
)
/usr/bin/unzip -t "$work/FTL-VN-Installer-$version-Windows.zip" >/dev/null
python3 tools/record_windows_build.py "$work" "$version"
