#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ ! -d "dist/AnimeRoulette" ]; then
  echo "Missing dist/AnimeRoulette. Run PyInstaller first."
  exit 1
fi

APPDIR="$ROOT/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -a dist/AnimeRoulette/. "$APPDIR/usr/bin/"
cat > "$APPDIR/usr/share/applications/animeroulette.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Anime Roulette
Comment=Spin your anime Plan to Watch list
Exec=AppRun
Icon=animeroulette
Categories=Game;Utility;
Terminal=false
EOF
cp "$ROOT/assets/animeroulette.svg" "$APPDIR/usr/share/icons/hicolor/256x256/apps/animeroulette.svg"
cp "$ROOT/assets/animeroulette.svg" "$APPDIR/animeroulette.svg"
cp "$ROOT/assets/animeroulette.svg" "$APPDIR/.DirIcon"
cp "$APPDIR/usr/share/applications/animeroulette.desktop" "$APPDIR/animeroulette.desktop"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/AnimeRoulette" "$@"
EOF
chmod +x "$APPDIR/AppRun"

ARCH=x86_64
TOOL="$ROOT/appimagetool"
if [ ! -x "$TOOL" ]; then
  curl -L "https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage" -o "$TOOL"
  chmod +x "$TOOL"
fi
ARCH="$ARCH" APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "$ROOT/dist/AnimeRoulette-x86_64.AppImage"
