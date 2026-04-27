# Projects Progress

A Linux Mint system tray app that tracks todo completion across your project folders.

![Python](https://img.shields.io/badge/python-3.8%2B-blue) ![GTK3](https://img.shields.io/badge/GTK-3-green) ![Linux](https://img.shields.io/badge/platform-Linux%20Mint-success)

## Features

- Lives in the system notification tray (AppIndicator3)
- Shows a progress bar per project based on a `todo.md` file
- Window hides on close — app keeps running in the tray
- Auto-refreshes every hour; manual refresh button always available
- Add/remove project folders via the UI or by editing the config JSON directly

## Todo file format

Place a `todo.md` (or `todos.md` / `todo.txt`) inside each project folder.  
List items where the entire content is wrapped in `~~strikethrough~~` are counted as **done**.  
Checkbox format `[x]` is also supported.

```markdown
- ~~Design the schema~~
- ~~Set up the repo~~
- Write tests
- [x] Add authentication
- Deploy to staging
```

Progress for this file: **3/5 (60%)**

## Requirements

All available by default on Linux Mint:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-appindicator3-0.1
```

## Install

```bash
git clone <repo-url>
cd projects-progress
./install.sh
```

`install.sh` registers the app in your application menu (`~/.local/share/applications/`).

To run directly without installing:

```bash
python3 projects_progress.py
```

## Configuration

Config is stored at `~/.config/projects-progress/config.json`:

```json
{
  "projects": [
    "~/projects/my-app",
    "~/projects/website",
    "/absolute/path/to/project"
  ]
}
```

You can edit this file by hand, or use the **+** button in the app header to add folders and the **×** button on each row to remove them.

## Usage

| Action | Result |
|---|---|
| Click tray icon | Show / Hide window |
| Right-click tray icon | Menu: Show/Hide · Refresh · Quit |
| `+` button (header) | Add a project folder |
| `×` button (row) | Remove a project from the list |
| Refresh button (header) | Re-scan all todos immediately |
| Double-click a row | Open project folder in file manager |

## Progress bar colours

| Colour | Meaning |
|---|---|
| Orange | Less than 50% done |
| Blue | 50% or more done |
| Green | 100% done |
