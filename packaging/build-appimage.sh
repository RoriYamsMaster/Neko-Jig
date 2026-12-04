#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d "dist/Neko-Jig" ]; then
  echo "Missing dist/Neko-Jig. Run PyInstaller first."
  exit 1
fi

APPDIR="$ROOT/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a dist/Neko-Jig/. "$APPDIR/usr/bin/"
cat > "$APPDIR/usr/share/applications/neko-jig.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Neko-Jig
Comment=Spin your anime Plan to Watch list
Exec=AppRun
Icon=neko-jig
Categories=Game;Utility;
Terminal=false
EOF
cp "$ROOT/assets/neko-jig.svg" "$APPDIR/usr/share/icons/hicolor/256x256/apps/neko-jig.svg"
cp "$ROOT/assets/neko-jig.svg" "$APPDIR/neko-jig.svg"
cp "$ROOT/assets/neko-jig.svg" "$APPDIR/.DirIcon"
cp "$APPDIR/usr/share/applications/neko-jig.desktop" "$APPDIR/neko-jig.desktop"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/Neko-Jig" "$@"
EOF
chmod +x "$APPDIR/AppRun"

ARCH=x86_64
TOOL="$ROOT/appimagetool"
if [ ! -x "$TOOL" ]; then
  curl -L "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage" -o "$TOOL"
  chmod +x "$TOOL"
fi
ARCH="$ARCH" APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "$ROOT/dist/Neko-Jig-x86_64.AppImage"
