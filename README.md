# Anime Roulette

A cross-platform desktop roulette for public anime Plan to Watch / Planning lists.

## Features

- Animated roulette wheel and random winner reveal
- Imports public AniList Planning lists
- Imports public Kitsu Planned anime lists
- Imports public MyAnimeList Plan to Watch lists (requires your own MAL API Client ID)
- Choose 10, 25, 50, 100, or the entire list for each spin
- Multiple appearance presets, custom accent colors, and background images
- Shows imported titles and opens the winner's anime page
- No account passwords are requested or stored

## Download packaged builds

The GitHub Actions workflow builds both targets:

- **Windows x64:** a standalone `AnimeRoulette.exe`
- **Linux x86_64:** an `AnimeRoulette-x86_64.AppImage`, intended for Nobara and other modern x86_64 Linux distributions

To create the builds, push this project to GitHub and either push a version tag such as `v1.0.0` or open **Actions → Build Anime Roulette → Run workflow**. Download the Windows and Linux artifacts from the completed workflow run.

## Run from source

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

## MyAnimeList setup

MAL's official API requires an API Client ID. Create an application in your MyAnimeList account's API settings, then paste its Client ID into the import dialog. The app does not ask for your MAL password.

## Build locally

### Windows x64

Run in Windows PowerShell:

```powershell
python -m pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name AnimeRoulette run.py
```

Output: `dist/AnimeRoulette.exe`.

### Linux AppImage

Build on an x86_64 Linux system. The supplied script uses `appimagetool` and downloads it if it is not already present.

```bash
python -m pip install -r requirements.txt
pyinstaller --noconfirm --clean --windowed --name AnimeRoulette run.py
chmod +x packaging/build-appimage.sh
./packaging/build-appimage.sh
```

Output: `dist/AnimeRoulette-x86_64.AppImage`.

On Nobara, make it executable and launch it:

```bash
chmod +x AnimeRoulette-x86_64.AppImage
./AnimeRoulette-x86_64.AppImage
```

## Notes

- The AppImage is built on Ubuntu 22.04 to provide a reasonably compatible Linux base. Some host graphics/audio libraries may still be required by Qt on a particular system.
- The Windows executable is built on Windows, not cross-compiled from Linux.
- Appearance preferences are saved locally. Background images are processed into a blurred app-config copy; the original image is never modified.
- MyAnimeList requires a developer Client ID. AniList and Kitsu public lists can be imported by username.
- API services can change their endpoints, access rules, or rate limits. If an import stops working, the corresponding provider adapter may need an update.
- This is a community project, not affiliated with MyAnimeList, AniList, or Kitsu.
