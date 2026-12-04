# Neko-Jig

A cross-platform desktop anime roulette for public **Plan to Watch / Planning** lists. Import your list, choose what goes on the wheel, and let Neko-Jig pick your next anime.

![Neko-Jig application screenshot](https://cdn.discordapp.com/attachments/966729532361031741/1578124090538066001/Screenshot_20261203_205449.png?ex=6b130e17&is=6b11bc97&hm=19caf407df450bde9fe6d77d5211b419f470a7a0a962e259e02afb7db0dd1386&animated=true)

## Features

### Import your anime list
- Import public **AniList Planning**, **Kitsu Planned**, and **MyAnimeList Plan to Watch** lists.
- AniList and Kitsu imports use your public username.
- MyAnimeList requires your own API Client ID.
- Neko-Jig never asks for your account password.

### Pick your next anime
- Animated roulette wheel with a winner reveal.
- Choose 10, 25, 50, 100, or your entire eligible list for the wheel.
- Manually enable or disable individual anime.
- Enable all, disable all, or reroll a random selection.
- Search your anime list; the search field stays available while switching tabs.
- A winner panel stays visible so you can keep track of the latest pick. You can disable the current winner from the panel.

### Filters and list management
- Filter by genre, release year, studio, and airing status (where the provider supplies that information).
- Genre matching can use **ANY** or **ALL** selected genres.
- Mark anime as favorites or add them to a blacklist.
- Show favorites only.
- Optional anti-repeat setting avoids the five most recent winners.

### Game modes
- **Classic:** spin for one anime.
- **Tournament:** head-to-head matchups decide an overall champion.
- **Marathon:** generate and save a randomized watch order.
- **Daily Pick:** get a consistent daily choice from your eligible list.
- **Survival:** eliminate anime one by one until one remains.

### Appearance, audio, and other tools
- Multiple themes, including Windows XP Luna, XP Royale Noir, Windows 95, Aero, Modern Dark, Cherry Blossom, Sakura Night, Mint, Cyberpunk, and Custom Gradient.
- Customize accent color, gradient colors, button shapes, background image, and background blur.
- Add a custom picture to the centre of the wheel.
- Choose wheel colour styles and save/load wheel profiles.
- Customize the spin-complete sound and optional background music, with separate volume controls.
- View pick statistics.
- Export and restore a JSON backup of supported app data and settings.
- Built-in Help pages explain getting started, choosing anime, game modes, and settings.

## Screenshots

### Importing a list

![Neko-Jig list import screenshot](https://cdn.discordapp.com/attachments/966729532361031741/1578124088407236821/Screenshot_20261203_205637.png?ex=6b130e16&is=6b11bc96&hm=dd3c2c2033b0ae1ed021de7449ab39fac4aacdb71ce5cf4a7b607868427ec826&animated=true)

## Download

The GitHub Actions workflow builds both supported packages:

- **Windows x64:** `Neko-Jig-Windows.exe`
- **Linux x86_64:** `Neko-Jig-x86_64.AppImage`

To download the latest build:

1. Open the repository's [Actions page](https://github.com/RoriYamsMaster/Neko-Jig/actions).
2. Select the latest successful **Build Neko-Jig** workflow run.
3. Scroll to **Artifacts** and download the Windows or Linux build.

Workflow artifacts are temporary GitHub downloads and may expire. The Linux AppImage is built on Ubuntu 22.04 and is intended for Nobara and other modern x86_64 Linux distributions.

## Run from source

Python 3.10 or newer is recommended.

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

MyAnimeList's official API requires an API Client ID.

1. Create an application in your MyAnimeList account's API settings.
2. Copy its Client ID.
3. In Neko-Jig, open **Import watchlist**, select **MyAnimeList**, and enter your username and Client ID.

Your MyAnimeList password is never requested.

## Build locally

### Windows x64

Run in Windows PowerShell:

```powershell
python -m pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --icon assets/neko-jig.ico --name Neko-Jig-Windows run.py
```

Output: `dist/Neko-Jig-Windows.exe`.

### Linux AppImage

Build on an x86_64 Linux system:

```bash
python -m pip install -r requirements.txt
pyinstaller --noconfirm --clean --windowed --name Neko-Jig run.py
chmod +x packaging/build-appimage.sh
./packaging/build-appimage.sh
```

Output: `dist/Neko-Jig-x86_64.AppImage`.

On Nobara, make it executable and launch it:

```bash
chmod +x dist/Neko-Jig-x86_64.AppImage
./dist/Neko-Jig-x86_64.AppImage
```

## Notes

- This project started as a personal app for me and my friends, and I eventually decided to publish it for everyone. AI was used throughout its development.
- Appearance preferences and other supported settings are saved locally.
- Custom background images are processed into an app-config copy; the original image is not modified.
- MyAnimeList requires a developer Client ID. AniList and Kitsu public lists can be imported by username.
- Available metadata and filters depend on what each list provider supplies.
- API services can change their endpoints, access rules, or rate limits. If an import stops working, the corresponding provider adapter may need an update.
- The AppImage is built on Ubuntu 22.04 to provide a reasonably compatible Linux base. Some host graphics or audio libraries may still be required by Qt on a particular system.
- The Windows executable is built on Windows, not cross-compiled from Linux.
- Neko-Jig is a community project and is not affiliated with MyAnimeList, AniList, or Kitsu.
- There are still issues to fix and more features planned. I'll keep working on improvements whenever I can!
