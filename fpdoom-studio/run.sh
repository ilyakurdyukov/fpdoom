#!/bin/sh
# הפעלה מתוך תיקיית הפרויקט (ללא התקנה)
cd "$(dirname "$0")" || exit 1
if [ -x .venv/bin/python ]; then
    PY=.venv/bin/python
else
    PY=python3
fi
if ! "$PY" -c 'import PySide6' >/dev/null 2>&1; then
    printf 'חסרה ספריית PySide6.\n'
    printf 'התקן אותה עם: sudo pacman -S python pyside6\n'
    printf 'או הרץ את ההתקנה: sh install.sh\n'
    exit 1
fi
exec "$PY" -m fpdstudio "$@"
