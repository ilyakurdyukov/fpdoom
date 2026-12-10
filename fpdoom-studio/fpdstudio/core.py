"""FPDoom Studio - core logic (no GUI imports, easy to test)."""

from __future__ import annotations

import json
import os
import pathlib
import shlex
import shutil
import subprocess

DATA = pathlib.Path(__file__).with_name("data") / "models.json"
CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser() / "fpdoom-studio.json"

# Free shareware Doom, in order of preference.
WAD_URLS = [
    "https://github.com/Doom-Utils/shareware-collection/raw/master/Doom%201.0/doom1.wad",
    "https://raw.githubusercontent.com/Doom-Utils/shareware-collection/master/Doom%201.0/doom1.wad",
]


def bundle_root():
    """Folder of the ready-made tools that come with the release, if any."""
    env = os.environ.get("FPDOOM_BUNDLE")
    candidates = []
    if env:
        candidates.append(pathlib.Path(env).expanduser())
    here = pathlib.Path(__file__).resolve().parent
    candidates += [here.parent / "bundle", here / "bundle",
                   pathlib.Path.home() / ".local/lib/fpdoom-studio/bundle",
                   pathlib.Path("/usr/lib/fpdoom-studio/bundle")]
    for path in candidates:
        if path.is_dir():
            return path
    return None


def bundle_file(*parts):
    root = bundle_root()
    if not root:
        return None
    path = root.joinpath(*parts)
    return path if path.exists() else None

# Apps that the FPdoom tree can run on the phone.
APPS = [
    {"id": "fpdoom", "name": "Doom", "bin": "fpdoom", "args": "", "wad": True,
     "about": "המשחק המקורי של הפרויקט. דורש קובץ WAD."},
    {"id": "wolf3d", "name": "Wolfenstein 3D", "bin": "fpbin/wolf3d.bin", "args": "",
     "wad": False, "about": "פורט של Wolfenstein 3D, דורש את קבצי המשחק."},
    {"id": "snes9x", "name": "SNES", "bin": "fpbin/snes9x.bin", "args": "", "wad": False,
     "about": "אמולטור Super Nintendo. טוען קובץ ROM."},
    {"id": "gnuboy", "name": "Game Boy", "bin": "fpbin/gnuboy.bin", "args": "", "wad": False,
     "about": "אמולטור Game Boy ו-Game Boy Color."},
    {"id": "infones", "name": "NES", "bin": "fpbin/infones.bin", "args": "", "wad": False,
     "about": "אמולטור Nintendo Entertainment System."},
    {"id": "chocolate-doom", "name": "Heretic / Hexen", "bin": "fpbin/chocolate-doom.bin",
     "args": "", "wad": True, "about": "פורט Chocolate Doom למשחקי Heretic ו-Hexen."},
    {"id": "fpbuild", "name": "Duke 3D / Blood", "bin": "fpbin/duke3d.bin", "args": "",
     "wad": False, "about": "מנוע Build למשחקי Duke Nukem 3D ו-Blood."},
]

OPTION_FIELDS = {
    "lcd": "lcd_id", "mac": "mac", "spi": "spi", "spi_mode": "spi_mode",
    "bl_extra": "bl_extra", "gpio_data": "gpio_data", "keyflags": "keyflags",
    "keyrows": "keyrows", "keycols": "keycols", "keymap": "keymap",
}


def load_models():
    return json.loads(DATA.read_text(encoding="utf-8"))


def find_model(models, name):
    for m in models:
        if m["name"] == name:
            return m
    return None


def default_profile():
    return {
        "model": "F+ F256",
        "chip": "SC6531E",
        "lcd": "240x320 GC9306",
        "boot_key": "*",
        "note": "",
        "spd_pre": [],
        "brightness": 50,
        "rotate": "3",
        "key_rotate": "",
        "lcd_id": "",
        "mac": "",
        "spi": "",
        "spi_mode": "",
        "bl_extra": "",
        "gpio_data": "",
        "keyflags": "",
        "keyrows": "",
        "keycols": "",
        "keymap": "",
        "gpio_init": False,
        "page_reset": False,
        "charger": 0,
        "extra_args": "",
        "app": "fpdoom",
        "app_args": "",
        "workdir": str(pathlib.Path("workdir").resolve()),
        "spd_dump": "spd_dump",
        "server": "../libc_server",
        "simple_mode": True,
        "fdl": "fpdoom.bin",
        "nor_fdl": "nor_fdl1.bin",
        "nor_addr": "0x40004000",
        "ram_loader": True,
    }


def clear_model_options(p):
    for key in OPTION_FIELDS.values():
        p[key] = ""
    p["gpio_init"] = False
    p["page_reset"] = False
    p["charger"] = 0
    p["extra_args"] = ""
    p["rotate"] = "3"
    p["key_rotate"] = ""


def apply_model(p, model):
    """Fill the profile from a tested-model preset and its README notes."""
    p["model"] = model["name"]
    p["chip"] = model["chip"]
    p["lcd"] = model["lcd"]
    p["boot_key"] = model["boot_key"]
    p["note"] = model.get("note", "")
    p["spd_pre"] = list(model.get("spd_pre", []))
    clear_model_options(p)
    extra = list(model.get("extra", []))
    if "--mac 0xa8" in " ".join(extra) and "Nobby" in model["name"]:
        p["rotate"] = ""  # Nobby 170B: no rotation
    tokens = shlex.split(" ".join(extra))
    i = 0
    unknown = []
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("--") and i + 1 < len(tokens):
            key = tok[2:]
            value = tokens[i + 1]
            if key == "rotate":
                parts = value.split(",")
                p["rotate"] = parts[0]
                p["key_rotate"] = parts[1] if len(parts) > 1 else ""
            elif key in OPTION_FIELDS:
                p[OPTION_FIELDS[key]] = value
            elif key == "gpio_init":
                p["gpio_init"] = True
                i += 1
                continue
            elif key == "charger" or key == "charge":
                p["charger"] = int(value)
            else:
                unknown += [tok, value]
        elif tok in ("--gpio_init", "--page_reset"):
            p[tok[2:]] = True
        else:
            unknown.append(tok)
        i += 2
    p["extra_args"] = " ".join(unknown)
    return p


def build_system_args(p):
    args = []
    if p.get("brightness") is not None:
        args += ["--bright", str(int(p["brightness"]))]
    if p.get("rotate"):
        if p.get("key_rotate"):
            args += ["--rotate", "%s,%s" % (p["rotate"], p["key_rotate"])]
        else:
            args += ["--rotate", str(p["rotate"])]
    if p.get("lcd_id"):
        args += ["--lcd", str(p["lcd_id"])]
    if p.get("mac"):
        args += ["--mac", str(p["mac"])]
    if p.get("spi"):
        args += ["--spi", str(p["spi"])]
    if p.get("spi_mode"):
        args += ["--spi_mode", str(p["spi_mode"])]
    if p.get("bl_extra"):
        args += ["--bl_extra", str(p["bl_extra"])]
    if p.get("gpio_data"):
        args += ["--gpio_data", str(p["gpio_data"])]
    if p.get("keyflags"):
        args += ["--keyflags", str(p["keyflags"])]
    if p.get("keyrows"):
        args += ["--keyrows", str(p["keyrows"])]
    if p.get("keycols"):
        args += ["--keycols", str(p["keycols"])]
    if p.get("keymap"):
        args += ["--keymap", str(p["keymap"])]
    if p.get("gpio_init"):
        args.append("--gpio_init")
    if p.get("page_reset"):
        args.append("--page_reset")
    if p.get("charger"):
        args += ["--charger", str(int(p["charger"]))]
    if p.get("extra_args", "").strip():
        args += shlex.split(p["extra_args"])
    return args


def app_by_id(app_id):
    for a in APPS:
        if a["id"] == app_id:
            return a
    return APPS[0]


def build_spd_command(p):
    cmd = [p.get("spd_dump") or "spd_dump"]
    cmd += shlex.split(" ".join(p.get("spd_pre") or []))
    cmd += ["fdl", p.get("nor_fdl") or "nor_fdl1.bin", p.get("nor_addr") or "0x40004000",
            "fdl", p.get("fdl") or "fpdoom.bin", "ram"]
    return cmd


def build_launch_command(p):
    app = app_by_id(p.get("app"))
    cmd = [p.get("server") or "../libc_server", "--"]
    cmd += build_system_args(p)
    cmd.append(app["bin"])
    if p.get("app_args", "").strip():
        cmd += shlex.split(p["app_args"])
    return cmd


def build_script(p):
    lines = ["#!/bin/sh", "# נוצר על ידי FPDoom Studio", "# %s (%s)" % (p.get("model", ""), p.get("chip", "")),
             "set -e", "cd %s" % shlex.quote(p.get("workdir") or ".")]
    lines.append("$SPD %s" % " ".join(shlex.quote(x) for x in build_spd_command(p)[0:]))
    launch = build_launch_command(p)
    lines.append("exec %s" % " ".join(shlex.quote(x) for x in launch))
    return "\n".join(lines) + "\n"


def scan_games(workdir):
    """List WAD/ROM files in the working directory."""
    found = []
    path = pathlib.Path(workdir)
    if not path.is_dir():
        return found
    for f in sorted(path.iterdir()):
        if f.is_file() and f.suffix.lower() in (".wad", ".rom", ".smc", ".sfc", ".gb", ".gbc", ".nes", ".pk3"):
            found.append({"name": f.name, "path": str(f), "size": f.stat().st_size})
    return found


def human_size(size):
    for unit in ("בתים", "KB", "MB", "GB"):
        if size < 1024:
            return "%d %s" % (size, unit) if unit == "בתים" else "%.1f %s" % (size, unit)
        size /= 1024.0
    return "%.1f TB" % size


def server_path(p):
    """Absolute path of libc_server, resolved from the working directory."""
    path = pathlib.Path(p.get("server") or "../libc_server").expanduser()
    if not path.is_absolute():
        path = pathlib.Path(p.get("workdir") or ".") / path
    return pathlib.Path(os.path.normpath(str(path)))


def repo_root(start=""):
    """Find the FPdoom source tree without asking the user."""
    def looks_like_repo(path):
        return ((path / "libc_server").is_dir()
                or (path / "build_sc6531.make").is_file())

    bases = []
    if os.environ.get("FPDOOM_REPO"):
        bases.append(pathlib.Path(os.environ["FPDOOM_REPO"]))
    if start:
        bases.append(pathlib.Path(start))
    bases += [pathlib.Path.cwd(), pathlib.Path.home()]
    for base in bases:
        try:
            parts = [base.resolve()] + list(base.resolve().parents)
        except OSError:
            continue
        for parent in parts:
            if looks_like_repo(parent):
                return parent
    home = pathlib.Path.home()
    for guess in ("fpdoom", "Projects/fpdoom", "Downloads/fpdoom", "src/fpdoom",
                  "git/fpdoom", "Documents/fpdoom"):
        if looks_like_repo(home / guess):
            return home / guess
    return None


def _first_file(paths):
    for path in paths:
        path = pathlib.Path(path).expanduser()
        if path.is_file() and (os.access(path, os.X_OK) or path.suffix == ".exe"):
            return str(path)
    return ""


def find_spd_dump(root=None):
    """Look for the spd_dump tool in the bundle, PATH and the usual places."""
    bundled = bundle_file("bin", "spd_dump")
    if bundled:
        return str(bundled)
    found = shutil.which("spd_dump")
    if found:
        return found
    home = pathlib.Path.home()
    dirs = []
    if root:
        dirs += [root / "spd_dump", root / "tools", root,
                 root.parent / "spreadtrum_flash", root / "spreadtrum_flash"]
    dirs += [home / "spd_dump", home / "spreadtrum_flash",
             home / ".local/bin", home / "bin", home / "Downloads/spd_dump",
             home / "Downloads/spreadtrum_flash"]
    names = ["spd_dump", "spd_dump.exe"]
    return _first_file(path / name for path in dirs for name in names)


def find_server(root=None):
    """Look for the built libc_server binary."""
    home = pathlib.Path.home()
    options = []
    bundled = bundle_file("bin", "libc_server")
    if bundled:
        options.append(bundled)
    if root:
        options += [root / "libc_server", root / "libc_server" / "libc_server"]
    options += [home / ".local/bin/libc_server", home / "libc_server"]
    return _first_file(options)


def find_workdir(root=None, home=None):
    """Pick a folder for game files. Prefer one that already has WAD files."""
    home = pathlib.Path(home) if home else pathlib.Path.home()
    options = []
    if root:
        options.append(root / "workdir")
    options += [home / "FPdoom/workdir", home / "fpdoom/workdir",
                home / "fpdoom-workdir", home / "Doom", home / "Downloads"]
    for path in options:
        if path.is_dir() and scan_games(str(path)):
            return str(path)
    for path in options:
        if path.is_dir():
            return str(path)
    return ""


def autodetect(p):
    """Fill missing paths by itself. Returns short Hebrew notes."""
    notes = []
    workdir = pathlib.Path(p.get("workdir") or ".")
    root = repo_root(str(workdir) if workdir.is_dir() else "")

    if not workdir.is_dir():
        found = find_workdir(root)
        if not found:
            default = pathlib.Path.home() / "FPdoom" / "workdir"
            try:
                default.mkdir(parents=True, exist_ok=True)
                found = str(default)
            except OSError:
                found = ""
        if found:
            p["workdir"] = found
            workdir = pathlib.Path(found)
            notes.append("תיקיית העבודה: %s" % found)

    spd = p.get("spd_dump") or ""
    if not (shutil.which(spd) or pathlib.Path(spd).expanduser().is_file()):
        found = find_spd_dump(root)
        if found:
            p["spd_dump"] = found
            notes.append("נמצא כלי spd_dump: %s" % found)
            spd = found

    current = server_path(p)
    if current.is_file():
        if not pathlib.Path(p.get("server") or "").is_absolute():
            p["server"] = str(current)
            notes.append("libc_server נמצא: %s" % current)
    else:
        found = find_server(root)
        if found:
            p["server"] = found
            notes.append("נמצא libc_server: %s" % found)

    # Firmware and the memory loader come with the release, so we copy them in.
    target = workdir / (p.get("fdl") or "fpdoom.bin")
    if workdir.is_dir() and not target.is_file():
        candidates = []
        bundled = bundle_file("firmware", target.name)
        if bundled:
            candidates.append(bundled)
        if root:
            candidates += [root / pointer for pointer in
                           ("fpdoom.bin", "release/fpdoom.bin", "bin/fpdoom.bin")]
        firmware = next((x for x in candidates if x.is_file()), None)
        if firmware:
            shutil.copyfile(firmware, target)
            notes.append("הקושחה הועתקה לתיקיית העבודה: %s" % target)

    loader = workdir / (p.get("nor_fdl") or "nor_fdl1.bin")
    if workdir.is_dir() and not loader.is_file():
        bundled = bundle_file("fdl", loader.name)
        if bundled:
            shutil.copyfile(bundled, loader)
            notes.append("קובץ הטעינה %s הועתק" % loader.name)

    # Other programs (Wolfenstein, SNES, Game Boy...) live in fpbin/.
    bundled_fpbin = bundle_file("firmware", "fpbin")
    if workdir.is_dir() and bundled_fpbin and not (workdir / "fpbin").is_dir():
        try:
            shutil.copytree(str(bundled_fpbin), str(workdir / "fpbin"))
            notes.append("הועתקו גם שאר המשחקים (fpbin)")
        except OSError:
            pass
    return notes


def wad_download_command(workdir):
    """Shell command that downloads doom1.wad and tries each mirror."""
    urls = " ".join(shlex.quote(u) for u in WAD_URLS)
    script = ("for u in %s; do curl -fL --retry 2 -o doom1.wad \"$u\" && exit 0; done; "
              "echo 'ההורדה נכשלה. בדוק את החיבור לאינטרנט.'; exit 1" % urls)
    return ["sh", "-c", script]


def phone_devices():
    """Return connected USB lines of Spreadtrum phones (vendor 1782).

    We do not rely on the lsusb program: it is often missing on Arch and the
    GUI would then never show the phone.  The kernel exposes the same data in
    /sys/bus/usb/devices, so we read it directly and fall back to lsusb when
    it exists.
    """
    found = []
    sysfs = pathlib.Path("/sys/bus/usb/devices")
    if sysfs.is_dir():
        for dev in sysfs.iterdir():
            try:
                vendor = (dev / "idVendor").read_text().strip().lower()
            except OSError:
                continue
            if vendor != "1782":
                continue
            product = ""
            try:
                product = (dev / "idProduct").read_text().strip()
            except OSError:
                pass
            bus = ""
            try:
                bus = (dev / "busnum").read_text().strip()
            except OSError:
                pass
            devnum = ""
            try:
                devnum = (dev / "devnum").read_text().strip()
            except OSError:
                pass
            label = "1782:%s" % product
            if bus and devnum:
                label = "Bus %s Device %s ID %s" % (bus, devnum, label)
            found.append(label)
    # lsusb is optional; merge its output without duplicates.
    try:
        out = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=4).stdout
        for line in out.splitlines():
            if "1782:" in line.lower() and line.strip() not in found:
                found.append(line.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return found


def diagnostics(p):
    """Return a list of (level, text). level: ok | warn | error."""
    out = []
    workdir = pathlib.Path(p.get("workdir") or ".")
    out.append(("ok" if workdir.is_dir() else "error",
                "תיקיית העבודה קיימת" if workdir.is_dir() else "תיקיית העבודה לא קיימת"))
    fdl = workdir / (p.get("fdl") or "fpdoom.bin")
    out.append(("ok" if fdl.is_file() else "warn",
                "קובץ הקושחה %s נמצא" % fdl.name if fdl.is_file()
                else "קובץ הקושחה %s לא נמצא בתיקיית העבודה" % fdl.name))
    server_ok = server_path(p).is_file() or bool(shutil.which(p.get("server") or ""))
    out.append(("ok" if server_ok else "warn",
                "libc_server נמצא" if server_ok else "libc_server לא נמצא. לחץ 'סדר אוטומטית'"))
    games = scan_games(workdir)
    if app_by_id(p.get("app"))["wad"]:
        out.append(("ok" if games else "warn",
                    "נמצאו %d קבצי משחק" % len(games) if games else "לא נמצאו קבצי WAD בתיקיית העבודה"))
    if p.get("rotate") == "":
        out.append(("warn", "ללא סיבוב: אם התצוגה הפוכה, בחר סיבוב ידנית"))
    if "monochrome" in (p.get("note") or "") or "מונוכרום" in (p.get("note") or ""):
        out.append(("warn", "מסך מונוכרום: התמיכה חלקית בחלק מהמכשירים"))
    if p.get("note"):
        out.append(("warn", "הערת מכשיר: " + p["note"]))
    return out


def load_profile(models):
    p = default_profile()
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf-8"))
        for key, value in saved.items():
            if key in p:
                p[key] = value
    except Exception:
        apply_model(p, find_model(models, p["model"]) or models[0])
    defaults = default_profile()
    for key in ("spd_dump", "server", "workdir", "fdl", "nor_fdl", "nor_addr"):
        if not str(p.get(key) or "").strip():
            p[key] = defaults[key]
    return p


def save_profile(p):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
