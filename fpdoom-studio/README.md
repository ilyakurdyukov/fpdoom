# FPDoom Studio — ממשק גרפי בעברית

תוכנת שולחן עבודה בעברית (מימין לשמאל, עיצוב כהה) להרצת **FPdoom** ושאר המשחקים
של הפרויקט הזה על פלאפונים פשוטים. היא מחליפה את שורת הפקודה: בוחרים דגם,
מסמנים אפשרויות, ולוחצים הרצה.

![מסך ההתחלה](assets/screenshot.png)

## התקנה מחבילת ההפצה (הכול כלול)

הורד את `fpdoom-studio-1.0-x86_64.tar.gz` מעמוד הגרסאות, חלץ, והרץ פקודה אחת:

```sh
cd fpdoom-studio-1.0-x86_64
sh install.sh
```

החבילה מכילה כבר את **כל** הכלים, ולכן אין צורך לקמפל או להוריד דבר:

| מה בחבילה | למה זה משמש |
|-----------|-------------|
| `bundle/bin/spd_dump` | העברת הקושמה לטלפון (בנוי כבר, סטטי עם libusb) |
| `bundle/bin/libc_server` | הרצת המשחק מהמחשב (בנוי כבר) |
| `bundle/fdl/nor_fdl1.bin`, `t117_fdl1.bin` | קובצי הטעינה של הטלפון |
| `bundle/firmware/fpdoom.bin` | קושמת המשחק, מוכנה לתוך הטלפון |
| `bundle/firmware/fpbin/` | גם Wolfenstein 3D, Duke 3D, SNES, Game Boy, NES, Heretic/Hexen |
| `fpdstudio/` | הממשק הגרפי בעברית |

ההתקנה מתקינה רק את `python` ו־`pyside6` (אם הם חסרים), מעתיקה את התוכנה
ל־`~/.local`, מכינה את תיקיית המשחקים `~/FPdoom/workdir`, מורידה את `doom1.wad`
ומותירה פרופיל מוכן. אחרי זה פותחים את **FPDoom Studio** מהתפריט — והכל ירוק.

## התקנה מתיקיית הפרויקט

```sh
cd fpdoom-studio
sh make_release.sh   # בונה את החבילה המלאה (דורש gcc ו־make)
cd dist/fpdoom-studio-1.0-x86_64 && sh install.sh
```

## שימוש בלי ידע טכני

המסך הראשון, **התחלה**, כולל שלושה צעדים:

1. בוחרים את דגם הטלפון מהרשימה (יש חיפוש).
2. לוחצים **סדר הכול אוטומטית**. התוכנה מחפשת בעצמה את `spd_dump`, את
   `libc_server`, את תיקיית העבודה ואת קובץ הקושחה.
3. מחברים את הטלפון בכבל USB ולוחצים **הפעל את המשחק**.

כפתור **מצב פשוט** בתפריט הצד מסתיר את כל המסכים המתקדמים. כדי לראות
אפשרויות מתקדמות (בהירות, סיבוב, נתיבי כלים), מסירים את הסימון.

## מה התוכנה עושה

| מסך | מה יש בו |
|-----|----------|
| **התחלה** | שלושת הצעדים, בדיקת מוכנות בצבעים (ירוק = מוכן, צהוב = חסר) וכפתור הפעלה גדול. |
| **המכשיר** | כל 109 הדגמים מהטבלה של הפרויקט. בחירת דגם ממלאת אוטומטית את השבב, המסך, מקש ההדלקה והאפשרויות המיוחדות שרשומות ב-README (‏`--lcd`, `--spi_mode`, `--bl_extra`, `--gpio_data`, `--keymap` ועוד). יש גם בהירות, סיבוב מסך, סיבוב מקשים, מצב טעינה וכל האפשרויות המתקדמות. |
| **המשחקים** | בחירת אפליקציה (Doom, Wolfenstein 3D, Duke 3D, SNES, Game Boy, NES, Heretic/Hexen), בחירת תיקיית עבודה, רשימת קובצי המשחק שבתיקייה, והורדה של `doom1.wad` (גרסת השיתוף החינמית). |
| **הרצה** | מציגה את שתי הפקודות המדויקות (העברת הקושחה ואחר כך המשחק), מאפשרת העתקה, שמירת סקריפט `.sh` והרצה אמיתית עם פלט חי. |
| **בדיקות** | נתיבי הכלים (`spd_dump`, `libc_server`, קובץ קושחה, FDL1), בדיקת מוכנות הפרויקט והסבר התקנה לארץ'. |

הפרופיל נשמר אוטומטית ב־`~/.config/fpdoom-studio.json`, כך שההגדרות נשארות בפעם הבאה.

## הרצה בלי התקנה

```sh
cd fpdoom-studio
./run.sh
```

או `python3 -m fpdstudio`. דרושות החבילות `python` ו־`pyside6`:

```sh
sudo pacman -S --needed python pyside6
```

להתקנה כחבילת מערכת (פקודה אחת במסך, אייקון בתפריט):

```sh
cd fpdoom-studio
makepkg -si
fpdoom-studio
```

## שימוש

1. במסך **המכשיר** בחר את הדגם שלך. אם הדגם לא ברשימה, בחר דגם דומה ומלא ידנית את `lcd` או `spi_mode`.
2. במסך **המשחקים** בחר את תיקיית העבודה. שם צריכים להיות `fpdoom.bin` וקובץ `doom1.wad`.
   אם אין `doom1.wad`, לחץ על כפתור ההורדה.
3. במסך **בדיקות** ודא ש־`spd_dump` ו־`libc_server` נמצאים.
4. חבר את הטלפון בכבל USB, הדלק אותו במצב ההדלקה המתאים לדגם (למשל `*`), ולחץ **הרצה**.

## איך זה עובד

התוכנה בונה את אותן פקודות שכתובות ב-README של הפרויקט:

```sh
spd_dump fdl nor_fdl1.bin 0x40004000 fdl fpdoom.bin ram
cd workdir && ../libc_server -- --bright 50 --rotate 3 fpdoom
```

* שלב 1 מעביר את הקושחה לזיכרון של הטלפון.
* שלב 2 מריץ את המשחק מול קבצי תיקיית העבודה.

## מבנה הקוד

```
make_release.sh          בניית חבילת ההפצה המלאה (כלים + קושחה + משחקים)
dist/                    החבילה המוכנה: fpdoom-studio-1.0-x86_64.tar.gz
fpdstudio/core.py        בניית הפקודות, פריסטים של דגמים, בדיקות (בלי GUI)
fpdstudio/app.py         הממשק הגרפי (Qt6 / PySide6)
fpdstudio/style.qss      עיצוב כהה
fpdstudio/data/models.json  רשימת הדגמים (נוצר מהטבלה של הפרויקט)
scripts/gen_models.py    בנייה מחדש של models.json מה-README
scripts/browserless_check.py  בדיקת Playwright מול דפדפן מרוחק (Browserless)
tests/test_core.py       בדיקות לוגיקה
packaging/               קובץ .desktop ו-PKGBUILD
```

## בדיקות

```sh
python3 -m unittest discover -s tests
```

## בדיקת דפדפן מרוחק (Browserless)

הסקריפט `scripts/browserless_check.py` מריץ דפדפן ב-Browserless, שירות דפדפן
מנוהל. הדפדפן אינו רץ על המחשב שלך. Playwright רק מתחבר אליו.

1. פתח חשבון ב-[browserless.io](https://browserless.io) והעתק את הטוקן
   מעמוד החשבון.
2. העתק את קובץ הדוגמה ושים בו את הטוקן:

```sh
cd fpdoom-studio
cp .env.example .env      # .env אינו נשמר בריפו
$EDITOR .env              # BROWSERLESS_TOKEN=<הטוקן שלך>
```

3. התקן את Playwright והרץ:

```sh
pip install playwright    # או: sudo pacman -S python-playwright
python3 scripts/browserless_check.py                 # פותח https://example.com
python3 scripts/browserless_check.py https://browserless.io
```

הפלט הוא שורת `HTTP 200 - <כותרת העמוד>`. אם `BROWSERLESS_TOKEN` ריק, הסקריפט
עוצר עם הסבר. אפשר גם להגדיר את הטוקן במשתנה סביבה בלי קובץ: `BROWSERLESS_TOKEN=... python3 scripts/browserless_check.py`.
בשביל אזור אחר של השירות אפשר להגדיר גם `BROWSERLESS_ENDPOINT`.

## הערות

* בחבילת ההפצה יש קושחה (`bundle/firmware/fpdoom.bin`). בתיקיית הפרויקט עצמה אין.
* `doom1.wad` היא גרסת השיתוף החינמית של Doom 1. מותר להוריד אותה, אבל לא להפיץ
  אותה. לכן החבילה מורידה אותה בהתקנה ולא אורזת אותה בפנים.
* סיבוב שגוי = תצוגה הפוכה. שנה את סיבוב המסך או סיבוב המקשים במסך "המכשיר".
* השתמש בתוכנה על אחריותך. הפרויקט מסופק כפי שהוא.
