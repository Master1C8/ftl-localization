#!/bin/zsh
set -euo pipefail
project_dir="${0:A:h:h}"
cd "$project_dir"
compiler="${WINDOWS_CC:-/opt/homebrew/bin/x86_64-w64-mingw32-gcc}"
windres="${WINDOWS_WINDRES:-/opt/homebrew/bin/x86_64-w64-mingw32-windres}"
for tool in "$compiler" "$windres" /opt/homebrew/bin/magick /usr/bin/sips /usr/bin/zip /usr/bin/unzip; do
  [[ -x "$tool" ]] || { echo "Required build tool is missing: $tool" >&2; exit 1; }
done
python3 tools/check_ru_settings_layout.py
python3 tools/check_ru_hangar_layout.py
python3 tools/check_ru_ftl_hud.py
python3 tools/check_ru_store_layout.py
python3 tools/prepare_windows_installer.py
version="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' App/Info.plist)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
parts=("${(@s:.:)version}")
mkdir -p dist/windows-builds
work="$(mktemp -d "$project_dir/dist/windows-builds/build.XXXXXX")"
stage="$work/FTL-ru-VN-Installer-$version-Windows"
mkdir -p "$stage/Resources"
cp -R Windows/Resources/ModPayload "$stage/Resources/ModPayload"
cp Windows/README.txt "$stage/README.txt"
/usr/bin/sips -s format png App/App.icns --out "$work/App.png" >/dev/null
/opt/homebrew/bin/magick "$work/App.png" -define icon:auto-resize=256,128,64,48,32,16 "$work/App.ico"
cp Windows/Installer.{manifest,rc} "$work/"
(
  cd "$work"
  "$windres" -DVERSION_MAJOR="${parts[1]}" -DVERSION_MINOR="${parts[2]}" -DVERSION_PATCH="${parts[3]}" \
    -DVERSION_TEXT="\\\"$version\\\"" Installer.rc -O coff -o InstallerResources.o
)
"$compiler" -std=c11 -O2 -Wall -Wextra -Werror -municode -mwindows -finput-charset=UTF-8 \
  Windows/FTLTranslationInstaller.c "$work/InstallerResources.o" \
  -o "$stage/FTL Russian VN Installer.exe" -lcomctl32 -lshell32 -lole32 -luuid
"$compiler" -std=c11 -O2 -Wall -Wextra -Werror -municode -finput-charset=UTF-8 \
  Windows/FTLInstallerCore.c -o "$stage/Resources/FTLInstallerCore.exe" -ladvapi32
# A separate fixture-only binary exposes crash/fault controls. Never distributed.
"$compiler" -std=c11 -O2 -Wall -Wextra -Werror -municode -DFTL_FAULT_TESTING -finput-charset=UTF-8 \
  Windows/FTLInstallerCore.c -o "$work/FTLInstallerCore-Tests.exe" -ladvapi32
(
  cd "$work"
  /usr/bin/zip -qrX "FTL-ru-VN-Installer-$version-Windows.zip" "${stage:t}"
)
/usr/bin/unzip -t "$work/FTL-ru-VN-Installer-$version-Windows.zip" >/dev/null
python3 tools/record_windows_build.py "$work" "$version"
