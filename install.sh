#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP_SRC="$SCRIPT_DIR/projects-progress.desktop"
DESKTOP_DST="$HOME/.local/share/applications/projects-progress.desktop"

# Update Exec path in the .desktop file to point to this install location
sed "s|Exec=python3 .*|Exec=python3 $SCRIPT_DIR/projects_progress.py|" \
    "$DESKTOP_SRC" > "$DESKTOP_DST"

chmod +x "$SCRIPT_DIR/projects_progress.py"

echo "Installed to $DESKTOP_DST"
echo "You can now launch 'Projects Progress' from your application menu."
echo ""
echo "To run it directly:  python3 $SCRIPT_DIR/projects_progress.py"
