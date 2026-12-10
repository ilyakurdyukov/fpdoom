#!/usr/bin/env python3
"""Build data/models.json from the FPDoom README table and model notes.

Usage: python3 scripts/gen_models.py [path/to/README.md]
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "fpdstudio" / "data" / "models.json"

# Extra options from the "notes" list at the end of the README.
# Key = exact model name from the table, value = (extra system args, hebrew note)
NOTES = {
    "Vertex M115": (["--lcd 0x807c89f0"], "מזהה מסך מיוחד"),
    "BQM 1406 Vitre": (["--lcd 0x807c89f0"], "מזהה מסך מיוחד"),
    "Nobby 170B": (["--mac 0xa8"], "אין סיבוב ואין כפתור אמצע"),
    "Smart Watch DZ09": (["--spi 0", "--lcd 0x80009307"], "שעון חכם: אין שליטה, רק הקלטות"),
    "BQ 3586 Tank Max": (["--bl_gpio 19"], "תאורה אחורית דורשת gpio"),
    "YX Q5 Kids Camera": (["--mac 0xa8"], "מצלמת ילדים: אין סיבוב"),
    "Alcatel 2019G": ([], "מקש חיוג משמש כמקש שמאלי"),
    "Texet TM-122": (["--lcd 0x80009106"], "מתקן רעידות במסך"),
    "Texet TM-130": (["--lcd 0x80009106"], "מתקן רעידות במסך"),
    "BQ 1800L One": (["--lcd 0x80009106"], "מתקן רעידות במסך"),
    "Texet TM-B307": (["--gpio_init"], "מונע הדלקת פנס"),
    "Texet TM-B316": (["--lcd 0x8083760f", "--rotate 1,0"], "מסך ומקשים בסיבוב שונה"),
    "Texet TM-B323": (["--rotate 3,0", "--keyflags 1"], "רזולוציה נדירה"),
    "Texet TM-B208": (["--rotate 3,0", "--keyflags 1"], "סיבוב מקשים"),
    "CHAKEYAKE T190": (["--rotate 3,0", "--keyflags 1"], "סיבוב מקשים"),
    "Tokky FP10": (["--lcd 0x7567"], "מסך מונוכרום"),
    "Fontel FP100": (["--lcd 0x7567"], "מסך מונוכרום"),
    "Joy's S16": (["--lcd 0x1230"], "מסך מונוכרום קטן"),
    "Vertex M114": (["--lcd 0x1230"], "מסך מונוכרום קטן"),
    "Digma Linx A106": (["--lcd 0x1230"], "מסך מונוכרום קטן"),
    "Joy's S19": (["--lcd 0x7565"], "מסך מונוכרום"),
    "LONG-CZ J9": (["--lcd 0x1306"], "מסך מונוכרום"),
    "Prestigio Wize J1": (["--lcd 0x80009106"], "מקשי 0 ו-# שונים"),
    "Texet TM-B322": (["--lcd 0x7567"], "מקש חיוג משמש כמקש שמאלי"),
    "Jinga Simple F170": (["--mac 0xd8"], "כיול מקשים"),
    "Inoi 284 Flip": (["--rotate 1,3", "--gpio_data -0x28,0x6d,0x67,-0x68"],
                      "מסך קדמי. למסך אחורי: --gpio_data 0x28,-0x6d,-0x67,0x68"),
    "i-TOP P100": (["--bl_extra rgb=0x20"], "תאורה אחורית"),
    "Nokia 110 4G (TA-1543)": (["--bl_extra rgb=0xe"], "תאורה אחורית"),
    "Nokia 106 4G (TA-1553)": (["--bl_extra rgb=0xe"], "תאורה אחורית"),
    "Nokia 3210 4G (TA-1618)": (["--spi_mode 1", "--bl_extra rgbw=0x14"], "מסך SPI"),
    "Philips Xenium E6500": (["--spi_mode 1", "--bl_extra rw=0x34"], "מסך SPI"),
    "HMD 2660 Flip (TA-1711)": (["--gpio_data -0x28,0x5f", "--bl_extra rgb=0x19"],
                                "מסך קדמי. למסך אחורי: --gpio_data 0x28,-0x5f --bl_extra w=0x2d"),
    "Samsung GT-E1200R": (["--keymap keymap_gt_e1200r.bin"], "דורש קובץ keymap מהגרסאות"),
    "Nokia 215 4G (TA-1278)": (["--spi_mode 1", "--bl_extra rgbw=0x16"], "מסך SPI"),
    "HMD 130 Music": (["--spi_mode 1", "--gpio_data -0x1c"], "מסך SPI"),
    "HMD 150 Music": (["--spi_mode 1", "--gpio_data -0x1c"], "מסך SPI"),
    "Fly FF177": (["--spi 0", "--lcd 0x80007c89"], "מזהה מסך מיוחד"),
    "BQM 2400 Taipei": (["--lcd 0x80313032"], "סיבוב 90 מעלות שבור"),
    "meanIT F3 MAX": (["--rotate 3,0"], "סיבוב מקשים"),
    "MKTEL M2023": (["--lcd 0x80006635"], "אם הצבעים הפוכים"),
    "MaxCom MM445": (["--spi_mode 1"], "מסך SPI"),
}


def parse_table(text):
    models = []
    in_table = False
    for line in text.splitlines():
        if line.startswith("|  # |"):
            in_table = True
            continue
        if in_table:
            if not line.strip().startswith("|"):
                break
            if re.match(r"^\|\s*-+", line) or "---" in line:
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 5 or not cells[0].isdigit():
                continue
            num, name, chip, lcd, boot = cells[0], cells[1], cells[2], cells[3], cells[4]
            models.append({
                "num": int(num),
                "name": name,
                "chip": chip,
                "lcd": lcd,
                "boot_key": boot,
            })
    return models


def main():
    readme = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "README.md"
    text = readme.read_text(encoding="utf-8")
    models = parse_table(text)
    if not models:
        raise SystemExit("no models found in %s" % readme)

    for m in models:
        args, note = NOTES.get(m["name"], ([], ""))
        m["extra"] = args
        m["note"] = note
        # Pre-commands for spd_dump, from the README notes.
        pre = []
        if m["chip"].startswith("SC6531") and m["name"].startswith("Nokia"):
            pre = ["end_data 0"]
        if m["chip"].startswith("UMS9117") and m["name"].startswith("Nokia"):
            pre = ["t117_exec_dist 0x314d"]
        m["spd_pre"] = pre

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(models, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote %d models -> %s" % (len(models), OUT))


if __name__ == "__main__":
    main()
