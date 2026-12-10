#!/bin/sh
# התקנה בלחיצה אחת של FPDoom Studio (ארץ' לינוקס).
# הפעלה:  sh install.sh
# אין צורך לקמפל שום דבר - כל הכלים נמצאים בתיקייה הזו.
set -e

DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PREFIX="$HOME/.local"
APP="$PREFIX/lib/fpdoom-studio"
WORKDIR="$HOME/FPdoom/workdir"

say() { printf '\n\033[1;33m== %s ==\033[0m\n' "$*"; }
die() { printf '\n\033[1;31mשגיאה: %s\033[0m\n' "$*" >&2; exit 1; }

if [ ! -d "$DIR/fpdstudio" ]; then
    die "התיקייה fpdstudio לא נמצאה ליד install.sh. חלץ את החבילה שוב."
fi
if [ ! -x "$DIR/bundle/bin/spd_dump" ] || [ ! -x "$DIR/bundle/bin/libc_server" ]; then
    die "הכלים המוכנים חסרים ב-bundle/bin. הורד את חבילת ההפצה המלאה."
fi

command -v python3 >/dev/null 2>&1 || \
    die "python3 לא נמצא. התקן אותו: sudo pacman -S python"

if ! python3 -c 'import PySide6' >/dev/null 2>&1; then
    if command -v pacman >/dev/null 2>&1; then
        say "מתקין את python ו-pyside6. ייתכן שיבקש סיסמת מנהל."
        sudo pacman -S --needed --noconfirm python pyside6
    else
        die "חסרה ספריית PySide6. התקן אותה עם pacman, ואז הרץ שוב."
    fi
fi
python3 -c 'import PySide6' >/dev/null 2>&1 || \
    die "PySide6 עדיין חסרה. הרץ: sudo pacman -S pyside6"

# usbutils מספק את פקודת lsusb (אופציונלי; התוכנה קוראת גם ישירות מ-/sys).
if command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --needed --noconfirm usbutils >/dev/null 2>&1 || true
fi

# הרשאה למשתמש רגיל לפתוח מכשירי Spreadtrum על USB (בלי sudo בכל הרצה).
if command -v sudo >/dev/null 2>&1; then
    printf 'SUBSYSTEM=="usb", ATTR{idVendor}=="1782", MODE="0666"\n' | \
        sudo tee /etc/udev/rules.d/51-fpdoom-studio.rules >/dev/null 2>&1 || true
    sudo udevadm control --reload-rules >/dev/null 2>&1 || true
    sudo udevadm trigger >/dev/null 2>&1 || true
fi

say "מעתיק את התוכנה אל $APP"
rm -rf "$APP"
install -d "$APP" "$PREFIX/bin" "$PREFIX/share/applications" \
    "$PREFIX/share/icons/hicolor/256x256/apps"
cp -r "$DIR/fpdstudio" "$APP/"
if [ -d "$DIR/bundle" ]; then
    cp -r "$DIR/bundle" "$APP/"
fi

say "מכין את תיקיית המשחקים: $WORKDIR"
install -d "$WORKDIR"
[ -f "$WORKDIR/nor_fdl1.bin" ] || \
    cp "$DIR/bundle/fdl/nor_fdl1.bin" "$WORKDIR/" 2>/dev/null || true
[ -f "$WORKDIR/fpdoom.bin" ] || \
    cp "$DIR/bundle/firmware/fpdoom.bin" "$WORKDIR/" 2>/dev/null || true
if [ -d "$DIR/bundle/firmware/fpbin" ] && [ ! -d "$WORKDIR/fpbin" ]; then
    cp -r "$DIR/bundle/firmware/fpbin" "$WORKDIR/" 2>/dev/null || true
fi

cat > "$PREFIX/bin/fpdoom-studio" <<EOF
#!/bin/sh
PYTHONPATH="$APP\${PYTHONPATH:+:\$PYTHONPATH}" exec python3 -m fpdstudio "\$@"
EOF
chmod 755 "$PREFIX/bin/fpdoom-studio"

# פרופיל מוכן, אם עדיין אין אחד. הנתיבים מצביעים על הכלים שבחבילה.
if [ ! -f "$HOME/.config/fpdoom-studio.json" ]; then
    FPD_APP="$APP" FPD_WORKDIR="$WORKDIR" python3 - <<'PY' || true
import json, os, pathlib
path = pathlib.Path.home() / ".config" / "fpdoom-studio.json"
path.parent.mkdir(parents=True, exist_ok=True)
profile = {
    "model": "F+ F256", "chip": "SC6531E", "lcd": "240x320 GC9306",
    "boot_key": "*", "note": "", "spd_pre": [], "brightness": 50,
    "rotate": "3", "key_rotate": "", "lcd_id": "", "mac": "", "spi": "",
    "spi_mode": "", "bl_extra": "", "gpio_data": "", "keyflags": "",
    "keyrows": "", "keycols": "", "keymap": "", "gpio_init": False,
    "page_reset": False, "charger": 0, "extra_args": "",
    "app": "fpdoom", "app_args": "",
    "workdir": os.environ["FPD_WORKDIR"],
    "spd_dump": os.path.join(os.environ["FPD_APP"], "bundle/bin/spd_dump"),
    "server": os.path.join(os.environ["FPD_APP"], "bundle/bin/libc_server"),
    "simple_mode": True, "fdl": "fpdoom.bin", "nor_fdl": "nor_fdl1.bin",
    "nor_addr": "0x40004000", "ram_loader": True,
}
path.write_text(json.dumps(profile, ensure_ascii=False, indent=1), encoding="utf-8")
PY
fi

say "מוריד את המשחק doom1.wad (אם אין עדיין)"
if [ ! -f "$WORKDIR/doom1.wad" ] && command -v curl >/dev/null 2>&1; then
    ( cd "$WORKDIR" &&
      curl -fL --retry 2 -o doom1.wad \
        "https://github.com/Doom-Utils/shareware-collection/raw/master/Doom%201.0/doom1.wad" \
      ) >/dev/null 2>&1 || \
        printf 'ההורדה נכשלה. אפשר ללחוץ על "הורדת משחק" בתוכנה.\n'
fi

if [ -f "$DIR/packaging/fpdoom-studio.desktop" ]; then
    sed "s|^Exec=.*|Exec=$PREFIX/bin/fpdoom-studio|" \
        "$DIR/packaging/fpdoom-studio.desktop" \
        > "$PREFIX/share/applications/fpdoom-studio.desktop"
fi
if [ -f "$DIR/packaging/fpdoom-studio.png" ]; then
    cp "$DIR/packaging/fpdoom-studio.png" \
        "$PREFIX/share/icons/hicolor/256x256/apps/fpdoom-studio.png"
fi
command -v update-desktop-database >/dev/null 2>&1 && \
    update-desktop-database "$PREFIX/share/applications" >/dev/null 2>&1 || true

say "ההתקנה הסתיימה. הכול מוכן."
printf 'פתח את תפריט האפליקציות, חפש "FPDoom" ולחץ.\n'
printf 'אפשר גם להריץ במסוף: %s\n' "$PREFIX/bin/fpdoom-studio"
