#!/usr/bin/env python3
"""
Projects Progress Tracker
Project folders are configured explicitly in ~/.config/projects-progress/config.json.
Todo files: todo.md / todos.md with list items, strikethrough (~~item~~) = done.
Runs as a system tray app — window hides on close, lives in the notification area.
"""

import os
import re
import json
import subprocess
import gi

gi.require_version("Gtk", "3.0")
try:
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3
    HAS_INDICATOR = True
except (ValueError, ImportError):
    HAS_INDICATOR = False

from gi.repository import Gtk, GLib, Gdk, Pango

CONFIG_FILE = os.path.expanduser("~/.config/projects-progress/config.json")
TODO_NAMES = {"todo.md", "todos.md", "todo.txt"}
REFRESH_INTERVAL = 3600  # seconds

CSS = b"""
window {
    background-color: #1e1e2e;
}
.project-row {
    border-radius: 8px;
    background-color: #2a2a3e;
    margin: 4px 0;
    padding: 10px 14px;
    border: 1px solid #3a3a5c;
}
.project-row:hover {
    background-color: #313150;
}
.project-name {
    font-size: 17px;
    font-weight: bold;
    color: #cdd6f4;
}
.project-count {
    font-size: 14px;
    color: #a6adc8;
}
.no-todo {
    font-size: 13px;
    color: #585b70;
    font-style: italic;
}
.remove-btn {
    padding: 0 2px;
    min-width: 0;
    min-height: 0;
    color: #585b70;
}
.remove-btn:hover {
    color: #f38ba8;
    background-color: #3a2a3e;
    border-radius: 4px;
}
.open-btn {
    padding: 0 2px;
    min-width: 0;
    min-height: 0;
    color: #585b70;
}
.open-btn:hover {
    color: #89b4fa;
    background-color: #2a3a5e;
    border-radius: 4px;
}
.toggle-btn {
    padding: 0 4px;
    min-width: 0;
    min-height: 0;
    font-size: 13px;
    color: #6c7086;
}
.toggle-btn:hover {
    color: #cdd6f4;
}
progress, trough {
    min-height: 6px;
    border-radius: 3px;
}
progress {
    background-color: #89b4fa;
}
trough {
    background-color: #313244;
}
.done progress {
    background-color: #a6e3a1;
}
.half progress {
    background-color: #fab387;
}
headerbar {
    background-color: #181825;
    border-bottom: 1px solid #313244;
    color: #cdd6f4;
}
headerbar title {
    color: #cdd6f4;
    font-weight: bold;
}
button {
    background-color: transparent;
    border: none;
    color: #cdd6f4;
}
button:hover {
    background-color: #313244;
    border-radius: 6px;
}
.empty-label {
    color: #585b70;
    font-style: italic;
}
.task-check {
    font-size: 14px;
    color: #585b70;
    min-width: 16px;
}
.task-check-done {
    font-size: 14px;
    color: #a6e3a1;
    min-width: 16px;
}
.task-label {
    font-size: 15px;
    color: #cdd6f4;
}
.task-label-done {
    font-size: 15px;
    color: #585b70;
}
"""


def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE) as f:
                data = json.load(f)
                # Normalise: expand ~ in all paths
                data["projects"] = [
                    os.path.expanduser(p) for p in data.get("projects", [])
                ]
                return data
        except Exception:
            pass
    return {"projects": []}


def save_config(config):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def find_todo_file(project_dir):
    try:
        for name in os.listdir(project_dir):
            if name.lower() in TODO_NAMES:
                return os.path.join(project_dir, name)
    except PermissionError:
        pass
    return None


def parse_todo(filepath):
    tasks = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                stripped = line.strip()
                m = re.match(r"^[-*+]\s+(.+)$|^\d+\.\s+(.+)$", stripped)
                if not m:
                    continue
                content = (m.group(1) or m.group(2)).strip()
                if re.fullmatch(r"~~.+~~", content):
                    tasks.append({"text": content[2:-2], "done": True})
                elif re.match(r"\[x\]\s+", content, re.IGNORECASE):
                    text = re.sub(r"^\[x\]\s+", "", content, flags=re.IGNORECASE)
                    tasks.append({"text": text, "done": True})
                else:
                    tasks.append({"text": content, "done": False})
    except Exception:
        pass
    done = sum(1 for t in tasks if t["done"])
    return done, len(tasks), tasks


def get_project_data(path):
    todo_file = find_todo_file(path)
    if todo_file:
        done, total, tasks = parse_todo(todo_file)
    else:
        done, total, tasks = 0, 0, []
    return {
        "name": os.path.basename(path),
        "path": path,
        "done": done,
        "total": total,
        "tasks": tasks,
        "has_todo": todo_file is not None,
    }


def tray_tooltip(projects):
    with_todos = [p for p in projects if p["has_todo"] and p["total"] > 0]
    if not with_todos:
        return "Projects Progress — no todos found"
    total_done = sum(p["done"] for p in with_todos)
    total_all = sum(p["total"] for p in with_todos)
    pct = int(total_done / total_all * 100) if total_all else 0
    return f"Projects Progress — {total_done}/{total_all} tasks done ({pct}%)"


class ProjectRow(Gtk.ListBoxRow):
    def __init__(self, project, on_remove):
        super().__init__()
        self.project = project
        self._expanded = False
        self._revealer = None
        self._toggle_btn = None
        self.get_style_context().add_class("project-row")
        self._build(on_remove)

    def toggle_tasks(self):
        if self._revealer is None:
            return
        self._expanded = not self._expanded
        self._revealer.set_reveal_child(self._expanded)
        if self._toggle_btn:
            self._toggle_btn.set_label("▼" if self._expanded else "▶")

    def _build(self, on_remove):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.add(box)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        box.pack_start(top, False, False, 0)

        p = self.project
        if p.get("tasks"):
            self._toggle_btn = Gtk.Button(label="▶")
            self._toggle_btn.get_style_context().add_class("toggle-btn")
            self._toggle_btn.set_tooltip_text("Show / hide tasks")
            self._toggle_btn.connect("clicked", lambda _: self.toggle_tasks())
            top.pack_start(self._toggle_btn, False, False, 0)

        name = Gtk.Label(label=self.project["name"])
        name.get_style_context().add_class("project-name")
        name.set_halign(Gtk.Align.START)
        name.set_hexpand(True)
        name.set_ellipsize(Pango.EllipsizeMode.END)
        top.pack_start(name, True, True, 0)

        if p["has_todo"] and p["total"] > 0:
            pct = int(p["done"] / p["total"] * 100)
            count = Gtk.Label(label=f'{p["done"]}/{p["total"]}  {pct}%')
            count.get_style_context().add_class("project-count")
            count.set_halign(Gtk.Align.END)
            top.pack_start(count, False, False, 0)

        rm_btn = Gtk.Button(label="×")
        rm_btn.get_style_context().add_class("remove-btn")
        rm_btn.set_tooltip_text("Remove from list")
        rm_btn.connect("clicked", lambda _: on_remove(self.project["path"]))
        top.pack_end(rm_btn, False, False, 0)

        open_btn = Gtk.Button()
        open_btn.set_image(
            Gtk.Image.new_from_icon_name("folder-open-symbolic", Gtk.IconSize.MENU)
        )
        open_btn.get_style_context().add_class("open-btn")
        open_btn.set_tooltip_text("Open folder")
        open_btn.connect(
            "clicked",
            lambda _, path=self.project["path"]: subprocess.Popen(["xdg-open", path]),
        )
        top.pack_end(open_btn, False, False, 0)

        if p["has_todo"] and p["total"] > 0:
            bar = Gtk.ProgressBar()
            fraction = p["done"] / p["total"]
            bar.set_fraction(fraction)
            ctx = bar.get_style_context()
            if fraction >= 1.0:
                ctx.add_class("done")
            elif fraction < 0.5:
                ctx.add_class("half")
            box.pack_start(bar, False, False, 0)

        elif not p["has_todo"]:
            note = Gtk.Label(label="no todo file")
            note.get_style_context().add_class("no-todo")
            note.set_halign(Gtk.Align.START)
            box.pack_start(note, False, False, 0)

        else:
            note = Gtk.Label(label="todo file is empty")
            note.get_style_context().add_class("no-todo")
            note.set_halign(Gtk.Align.START)
            box.pack_start(note, False, False, 0)

        if p.get("tasks"):
            self._revealer = Gtk.Revealer()
            self._revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
            self._revealer.set_transition_duration(150)
            self._revealer.set_reveal_child(False)

            task_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            task_box.set_margin_top(6)
            task_box.set_margin_start(4)

            for task in p["tasks"]:
                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

                check = Gtk.Label(label="✓" if task["done"] else "○")
                check.get_style_context().add_class(
                    "task-check-done" if task["done"] else "task-check"
                )
                row_box.pack_start(check, False, False, 0)

                lbl = Gtk.Label(label=task["text"])
                lbl.set_halign(Gtk.Align.START)
                lbl.set_hexpand(True)
                lbl.set_ellipsize(Pango.EllipsizeMode.END)
                lbl.get_style_context().add_class(
                    "task-label-done" if task["done"] else "task-label"
                )
                row_box.pack_start(lbl, True, True, 0)

                task_box.pack_start(row_box, False, False, 0)

            self._revealer.add(task_box)
            box.pack_start(self._revealer, False, False, 0)


class ProjectsApp:
    def __init__(self):
        self.config = load_config()
        self._build_window()
        self._build_tray()
        self.refresh()
        GLib.timeout_add_seconds(REFRESH_INTERVAL, self._auto_refresh)

    # ── Window ────────────────────────────────────────────────────────────────

    def _build_window(self):
        self.window = Gtk.Window(title="Projects Progress")
        self.window.set_default_size(600, 580)
        self.window.set_resizable(True)
        self.window.connect("delete-event", self._on_window_close)

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.props.title = "Projects Progress"

        refresh_btn = Gtk.Button()
        refresh_btn.set_image(
            Gtk.Image.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        )
        refresh_btn.set_tooltip_text("Refresh now")
        refresh_btn.connect("clicked", lambda _: self.refresh())
        header.pack_end(refresh_btn)

        add_btn = Gtk.Button()
        add_btn.set_image(
            Gtk.Image.new_from_icon_name("list-add-symbolic", Gtk.IconSize.BUTTON)
        )
        add_btn.set_tooltip_text("Add project folder")
        add_btn.connect("clicked", self._add_folder)
        header.pack_end(add_btn)

        self.window.set_titlebar(header)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.window.add(outer)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer.pack_start(scroll, True, True, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.set_margin_start(12)
        self.listbox.set_margin_end(12)
        self.listbox.set_margin_top(8)
        self.listbox.set_margin_bottom(12)
        scroll.add(self.listbox)
        self.listbox.connect("row-activated", self._open_project)

    def _on_window_close(self, window, event):
        window.hide()
        return True

    # ── Tray ──────────────────────────────────────────────────────────────────

    def _build_tray(self):
        if HAS_INDICATOR:
            self.indicator = AppIndicator3.Indicator.new(
                "projects-progress",
                "utilities-system-monitor",
                AppIndicator3.IndicatorCategory.APPLICATION_STATUS,
            )
            self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
            self.indicator.set_menu(self._build_tray_menu())
        else:
            self.status_icon = Gtk.StatusIcon.new_from_icon_name(
                "utilities-system-monitor"
            )
            self.status_icon.set_tooltip_text("Projects Progress")
            self.status_icon.connect("activate", lambda _: self._toggle_window())
            self.status_icon.connect(
                "popup-menu",
                lambda icon, btn, t: self._build_tray_menu().popup(
                    None, None, None, None, btn, t
                ),
            )

    def _build_tray_menu(self):
        menu = Gtk.Menu()

        show_item = Gtk.MenuItem(label="Show / Hide")
        show_item.connect("activate", lambda _: self._toggle_window())
        menu.append(show_item)

        refresh_item = Gtk.MenuItem(label="Refresh")
        refresh_item.connect("activate", lambda _: self.refresh())
        menu.append(refresh_item)

        menu.append(Gtk.SeparatorMenuItem())

        quit_item = Gtk.MenuItem(label="Quit")
        quit_item.connect("activate", lambda _: Gtk.main_quit())
        menu.append(quit_item)

        menu.show_all()
        return menu

    def _toggle_window(self):
        if self.window.get_visible():
            self.window.hide()
        else:
            self.window.show_all()
            self.window.present()

    # ── Data ──────────────────────────────────────────────────────────────────

    def refresh(self):
        for child in self.listbox.get_children():
            self.listbox.remove(child)

        paths = self.config.get("projects", [])

        if not paths:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label()
            lbl.set_markup(
                '<span foreground="#585b70" style="italic">'
                'No projects configured.\nClick + to add a folder.</span>'
            )
            lbl.set_justify(Gtk.Justification.CENTER)
            lbl.set_margin_top(40)
            lbl.set_margin_bottom(40)
            row.add(lbl)
            self.listbox.add(row)
        else:
            projects = []
            for path in paths:
                if os.path.isdir(path):
                    p = get_project_data(path)
                    projects.append(p)
                    self.listbox.add(ProjectRow(p, self._remove_project))
                else:
                    # Path no longer exists — show a warning row
                    row = Gtk.ListBoxRow()
                    lbl = Gtk.Label()
                    name = os.path.basename(path)
                    lbl.set_markup(
                        f'<span foreground="#f38ba8">{name}</span>'
                        f'  <span foreground="#585b70" size="small">path not found</span>'
                    )
                    lbl.set_halign(Gtk.Align.START)
                    lbl.set_margin_top(8)
                    lbl.set_margin_bottom(8)
                    lbl.set_margin_start(4)
                    row.add(lbl)
                    self.listbox.add(row)
                    projects.append({"has_todo": False, "done": 0, "total": 0})

            tip = tray_tooltip(projects)
            if HAS_INDICATOR:
                self.indicator.set_title(tip)
            else:
                self.status_icon.set_tooltip_text(tip)

        self.listbox.show_all()
        return True

    def _auto_refresh(self):
        self.refresh()
        return True

    def _remove_project(self, path):
        name = os.path.basename(path)
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text=f'Remove "{name}" from tracking?',
        )
        dialog.format_secondary_text(path)
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.YES:
            return
        self.config["projects"] = [
            p for p in self.config["projects"] if p != path
        ]
        save_config(self.config)
        self.refresh()

    def _add_folder(self, _):
        dialog = Gtk.FileChooserDialog(
            title="Add Project Folder",
            parent=self.window,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            "Add", Gtk.ResponseType.OK,
        )
        if dialog.run() == Gtk.ResponseType.OK:
            path = dialog.get_filename()
            if path not in self.config["projects"]:
                self.config["projects"].append(path)
                save_config(self.config)
                self.refresh()
        dialog.destroy()

    def _open_project(self, listbox, row):
        if isinstance(row, ProjectRow):
            row.toggle_tasks()

    def run(self):
        self.window.show_all()
        Gtk.main()


def main():
    app = ProjectsApp()
    app.run()


if __name__ == "__main__":
    main()
