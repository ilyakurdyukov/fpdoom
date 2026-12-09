#!/bin/sh
# בניית חבילת הפצה מוכנה של FPDoom Studio: התוכנה + כל הכלים + הקושחה.
# דורש: gcc, make, curl, tar, python3.  הפעלה:  sh make_release.sh
set -eu

VERSION="1.0"
NAME="fpdoom-studio-$VERSION-x86_64"
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BUILD="$DIR/.build"
DIST="$DIR/dist"
OUT="$DIST/$NAME"
LIBUSB_VER="1.0.27"
FPDOOM_TAG="1.20251101"
SPD_TAG="1.20260403"

say() { printf '\n\033[1;33m== %s ==\033[0m\n' "$*"; }

for tool in gcc make curl python3 tar; do
    command -v "$tool" >/dev/null 2>&1 || { echo "חסר $tool" >&2; exit 1; }
done

mkdir -p "$BUILD"
cd "$BUILD"

# ---------------------------------------------------------------- libusb static
if [ ! -f "$BUILD/libusb/lib/libusb-1.0.a" ]; then
    say "בונה libusb $LIBUSB_VER (סטטי)"
    [ -f "libusb-$LIBUSB_VER.tar.bz2" ] || \
        curl -sSfL -o "libusb-$LIBUSB_VER.tar.bz2" \
            "https://github.com/libusb/libusb/releases/download/v$LIBUSB_VER/libusb-$LIBUSB_VER.tar.bz2"
    rm -rf "libusb-$LIBUSB_VER"
    tar xjf "libusb-$LIBUSB_VER.tar.bz2"
    ( cd "libusb-$LIBUSB_VER" &&
      ./configure --enable-static --disable-shared --disable-udev \
          --prefix="$BUILD/libusb" >/dev/null &&
      make -j"$(nproc)" >/dev/null && make install >/dev/null )
fi

# ---------------------------------------------------------------- spd_dump
if [ ! -x "$BUILD/spd_dump" ]; then
    say "בונה את spd_dump"
    [ -f spreadtrum_flash.tar.gz ] || \
        curl -sSfL -o spreadtrum_flash.tar.gz \
            "https://github.com/ilyakurdyukov/spreadtrum_flash/archive/refs/heads/master.tar.gz"
    rm -rf spreadtrum_flash-main
    tar xzf spreadtrum_flash.tar.gz
    ( cd spreadtrum_flash-main &&
      gcc -s -O2 -std=c99 -DUSE_LIBUSB=1 -I"$BUILD/libusb/include" \
          -o "$BUILD/spd_dump" spd_dump.c \
          "$BUILD/libusb/lib/libusb-1.0.a" -lpthread )
fi

# ---------------------------------------------------------------- libc_server
if [ ! -x "$BUILD/libc_server" ]; then
    say "בונה את libc_server"
    gcc -s -O2 -std=c99 -DUSE_LIBUSB=1 -I"$BUILD/libusb/include" \
        -o "$BUILD/libc_server" "$DIR/../libc_server/libc_server.c" \
        "$BUILD/libusb/lib/libusb-1.0.a" -lpthread
fi

# ---------------------------------------------------------------- FDL loaders
for fdl in nor_fdl1.bin t117_fdl1.bin; do
    if [ ! -f "$BUILD/$fdl" ]; then
        say "מוריד את $fdl"
        curl -sSfL -o "$BUILD/$fdl" \
            "https://github.com/ilyakurdyukov/spreadtrum_flash/releases/download/$SPD_TAG/$fdl"
    fi
done

# ---------------------------------------------------------------- firmware bins
if [ ! -d "$BUILD/prebuilt" ]; then
    say "מוריד את הקושחה והמשחקים הבנויים"
    [ -f prebuilt.7z ] || \
        curl -sSfL -o prebuilt.7z \
            "https://github.com/ilyakurdyukov/fpdoom/releases/download/$FPDOOM_TAG/prebuilt_fix19.7z"
    if python3 -c 'import py7zr' >/dev/null 2>&1; then
        python3 -c "import py7zr; py7zr.SevenZipFile('prebuilt.7z').extractall('prebuilt')"
    elif command -v 7z >/dev/null 2>&1; then
        mkdir -p prebuilt && 7z x -y -oprebuilt prebuilt.7z >/dev/null
    else
        say "מתקין כלי לחילוץ 7z בתיקיית build"
        python3 -m venv "$BUILD/venv"
        "$BUILD/venv/bin/pip" install -q py7zr
        "$BUILD/venv/bin/python" -c \
            "import py7zr; py7zr.SevenZipFile('prebuilt.7z').extractall('prebuilt')"
    fi
fi
[ -f "$BUILD/prebuilt/sdcard/fpbin/fpdoom.bin" ] || \
    { echo "לא נמצא fpdoom.bin בקובץ שהורד" >&2; exit 1; }

# ---------------------------------------------------------------- assemble
say "מרכיב את החבילה"
rm -rf "$OUT"
mkdir -p "$OUT/bundle/bin" "$OUT/bundle/fdl" "$OUT/bundle/firmware" "$OUT/packaging"
cp -r "$DIR/fpdstudio" "$OUT/"
cp "$DIR/install.sh" "$OUT/"
cp "$DIR/run.sh" "$OUT/"
cp "$DIR/README.md" "$OUT/" 2>/dev/null || true
cp "$DIR/packaging/"* "$OUT/packaging/" 2>/dev/null || true
cp "$BUILD/spd_dump" "$BUILD/libc_server" "$OUT/bundle/bin/"
cp "$BUILD/nor_fdl1.bin" "$BUILD/t117_fdl1.bin" "$OUT/bundle/fdl/"
cp "$BUILD/prebuilt/sdcard/fpbin/fpdoom.bin" "$OUT/bundle/firmware/"
cp -r "$BUILD/prebuilt/sdcard/fpbin" "$OUT/bundle/firmware/"
chmod 755 "$OUT/bundle/bin/"* "$OUT/install.sh" "$OUT/run.sh"
find "$OUT" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

say "אורז"
( cd "$DIST" && tar czf "$NAME.tar.gz" "$NAME" )
ls -lh "$DIST/$NAME.tar.gz"
printf '\nמוכן: %s\n' "$DIST/$NAME.tar.gz"
