# Projects Progress — CLAUDE.md

## What this project is

A Linux Mint system tray app (Python + GTK3) that tracks todo completion across multiple project folders. It lives in the notification area and shows a window with per-project progress bars.

## Files

- `projects_progress.py` — the entire app (single file, no package structure)
- `projects-progress.desktop` — app menu entry for Linux Mint
- `install.sh` — symlinks the `.desktop` file into `~/.local/share/applications/`

## Runtime config

User config is stored at `~/.config/projects-progress/config.json`:

```json
{
  "projects": [
    "~/projects/progress/my-app",
    "/home/user/other/project"
  ]
}
```

Projects are **explicit paths**, not a scanned root folder. The user adds/removes them via the `+` and `×` buttons in the UI, or by editing the JSON directly.

## How todo progress is calculated

Each project folder is checked for a todo file (`todo.md`, `todos.md`, `todo.txt` — case-insensitive). The file is parsed line by line:

- Any line matching `^[-*+] ...` or `^\d+\. ...` is a todo item
- Strikethrough `~~item~~` (entire content) = **done**
- Checkbox `[x] item` (case-insensitive) = **done**
- Progress = `done / total`

## Key constants (top of file)

| Constant | Value | Purpose |
|---|---|---|
| `CONFIG_FILE` | `~/.config/projects-progress/config.json` | User config path |
| `TODO_NAMES` | `{"todo.md", "todos.md", "todo.txt"}` | Recognised todo filenames |
| `REFRESH_INTERVAL` | `3600` | Auto-refresh in seconds (1 hour) |

## Architecture

- `ProjectsApp` — main class, owns window + tray
- `ProjectRow(Gtk.ListBoxRow)` — one row per project with progress bar and remove button
- `load_config / save_config` — read/write JSON config
- `find_todo_file / parse_todo / get_project_data` — pure data functions, no GTK

## Tray behaviour

Uses `AppIndicator3` if available (`gir1.2-appindicator3-0.1`), falls back to `Gtk.StatusIcon`. Closing the window hides it; the app keeps running. Quit is only in the tray right-click menu.

## Dependencies

```bash
# All available by default on Linux Mint
python3-gi
gir1.2-gtk-3.0
gir1.2-appindicator3-0.1   # tray icon (optional but present on Mint)
```

## Running

```bash
python3 projects_progress.py
```

## What does NOT exist yet

- Nested folder scanning (currently only looks for todo file directly inside the project dir)
- Multiple todo files per project (only the first match is used)
- Notifications when a project reaches 100%
