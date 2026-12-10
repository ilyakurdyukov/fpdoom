"""FPDoom Studio - Hebrew RTL graphical launcher for FPdoom (Arch Linux, Qt6)."""

import os
import pathlib
import shlex
import shutil
import sys

from PySide6.QtCore import Qt, QProcess, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame,
    QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QSlider, QSpinBox, QStackedWidget, QToolButton, QVBoxLayout,
    QWidget,
)

from . import core

HERE = pathlib.Path(__file__).resolve().parent
PAGE_START, PAGE_DEVICE, PAGE_GAMES, PAGE_RUN, PAGE_TOOLS = range(5)
ROTATIONS = [("ללא סיבוב", ""), ("90°", "1"), ("180°", "2"), ("270° (ברירת מחדל)", "3"), ("90°-", "-1")]
CHARGERS = [("כבוי", 0), ("טעינה רגילה", 1), ("המשך עבודה על USB בלי סוללה", 2)]


def h1(text):
    label = QLabel(text)
    label.setObjectName("h1")
    return label


def hint(text):
    label = QLabel(text)
    label.setObjectName("hint")
    label.setWordWrap(True)
    return label


def card():
    frame = QFrame()
    frame.setObjectName("card")
    return frame


def step_label(number, text):
    label = QLabel('<span style="color:#ff6b35;font-weight:800">%s</span>  %s' % (number, text))
    label.setTextFormat(Qt.RichText)
    label.setObjectName("step")
    label.setMinimumHeight(26)
    return label


def scrollable(inner):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(inner)
    return area


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.models = core.load_models()
        self.profile = core.load_profile(self.models)
        self.process = None
        self.queue = []
        self._ready = False
        self._syncing = False
        self.setWindowTitle("FPDoom Studio")
        self.resize(1180, 860)
        self.setMinimumSize(940, 660)
        self._build()
        self._ready = True
        self._apply_simple(bool(self.profile.get("simple_mode", True)))
        self.refresh_all()
        self.auto_setup()

    # ---------------------------------------------------------------- layout
    def _build(self):
        root = QWidget()
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._sidebar())

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(28, 22, 28, 18)
        body_layout.setSpacing(14)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._page_start())
        self.stack.addWidget(self._page_device())
        self.stack.addWidget(self._page_games())
        self.stack.addWidget(self._page_run())
        self.stack.addWidget(self._page_tools())
        body_layout.addWidget(self.stack, 1)
        body_layout.addWidget(self._status_bar())
        outer.addWidget(body, 1)
        self.setCentralWidget(root)

    def _sidebar(self):
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(255)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(18, 26, 18, 20)
        layout.setSpacing(6)

        logo = QLabel("FP")
        logo.setObjectName("logo")
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedSize(56, 56)
        layout.addWidget(logo, 0, Qt.AlignHCenter)

        title = QLabel("FPDoom Studio")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        sub = QLabel("דום בפלאפון פשוט")
        sub.setObjectName("subtitle")
        sub.setAlignment(Qt.AlignCenter)
        layout.addWidget(sub)
        layout.addSpacing(18)

        self.nav_group = QButtonGroup(self)
        self.nav_buttons = {}
        items = [("▶  התחלה", PAGE_START), ("●  המכשיר", PAGE_DEVICE),
                 ("●  המשחקים", PAGE_GAMES), ("●  הרצה", PAGE_RUN),
                 ("●  בדיקות", PAGE_TOOLS)]
        for text, index in items:
            button = QToolButton()
            button.setText(text)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setChecked(index == PAGE_START)
            button.clicked.connect(lambda _=False, i=index: self.go(i))
            self.nav_group.addButton(button, index)
            self.nav_buttons[index] = button
            layout.addWidget(button)

        layout.addStretch(1)
        self.simple_check = QCheckBox("מצב פשוט")
        self.simple_check.setChecked(bool(self.profile.get("simple_mode", True)))
        self.simple_check.setToolTip("מצב פשוט מסתיר את המסכים המתקדמים")
        self.simple_check.toggled.connect(self.toggle_simple)
        layout.addWidget(self.simple_check)
        self.side_state = QLabel()
        self.side_state.setObjectName("sideState")
        self.side_state.setWordWrap(True)
        layout.addWidget(self.side_state)
        return side

    def _status_bar(self):
        bar = QFrame()
        bar.setObjectName("statusbar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(10)
        self.back_button = QPushButton("→ חזרה להתחלה")
        self.back_button.clicked.connect(lambda: self.go(PAGE_START))
        self.back_button.hide()
        layout.addWidget(self.back_button)
        caption = QLabel("פקודה:")
        caption.setObjectName("hint")
        self.command_line = QLineEdit()
        self.command_line.setReadOnly(True)
        self.command_line.setObjectName("command")
        self.command_line.setLayoutDirection(Qt.LeftToRight)
        layout.addWidget(caption)
        layout.addWidget(self.command_line, 1)

        copy = QPushButton("העתקה")
        copy.clicked.connect(self.copy_command)
        run = QPushButton("▶  הרצה")
        run.setObjectName("primary")
        run.clicked.connect(self.run_commands)
        layout.addWidget(copy)
        layout.addWidget(run)
        return bar

    # ------------------------------------------------------------------ start
    def _page_start(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(h1("הפעלת המשחק"))
        layout.addWidget(hint("שלושה צעדים קצרים. אין צורך בשורת פקודה."))

        pick = card()
        pick_layout = QVBoxLayout(pick)
        pick_layout.setContentsMargins(18, 14, 18, 14)
        pick_layout.setSpacing(9)
        pick_layout.addWidget(step_label("1", "בחר את דגם הטלפון"))
        self.start_search = QLineEdit()
        self.start_search.setPlaceholderText("חיפוש דגם…")
        self.start_search.textChanged.connect(self.start_filter_models)
        self.start_model = QComboBox()
        self.start_model.currentIndexChanged.connect(self.start_model_changed)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.start_search, 1)
        row.addWidget(self.start_model, 2)
        pick_layout.addLayout(row)
        self.start_info = QLabel()
        self.start_info.setObjectName("hint")
        self.start_info.setWordWrap(True)
        pick_layout.addWidget(self.start_info)
        layout.addWidget(pick)

        check = card()
        check_layout = QVBoxLayout(check)
        check_layout.setContentsMargins(18, 14, 18, 14)
        check_layout.setSpacing(8)
        check_layout.addWidget(step_label("2", "בדוק שהכול מוכן"))
        self.start_rows = QVBoxLayout()
        self.start_rows.setSpacing(4)
        check_layout.addLayout(self.start_rows)
        buttons = QHBoxLayout()
        fix = QPushButton("סדר הכול אוטומטית")
        fix.clicked.connect(self.auto_setup)
        folder = QPushButton("בחירת תיקייה…")
        folder.clicked.connect(self.choose_workdir)
        command = QPushButton("הצג את הפקודה")
        command.clicked.connect(lambda: self.go(PAGE_RUN))
        game = QPushButton("הורדת משחק (doom1.wad)")
        game.clicked.connect(self.download_wad)
        for widget in (fix, folder, game, command):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        check_layout.addLayout(buttons)
        layout.addWidget(check)

        play = card()
        play_layout = QVBoxLayout(play)
        play_layout.setContentsMargins(18, 16, 18, 16)
        play_layout.setSpacing(10)
        play_layout.addWidget(step_label("3", "הפעל"))
        self.start_hint = hint("")
        play_layout.addWidget(self.start_hint)
        self.start_run = QPushButton("▶   הפעל את המשחק")
        self.start_run.setObjectName("big")
        self.start_run.setMinimumHeight(56)
        self.start_run.setCursor(Qt.PointingHandCursor)
        self.start_run.clicked.connect(self.start_play)
        play_layout.addWidget(self.start_run)
        layout.addWidget(play)
        layout.addStretch(1)
        return page

    def _set_row(self, layout, level, text, index):
        while layout.count() <= index:
            label = QLabel()
            label.setWordWrap(True)
            layout.addWidget(label)
        label = layout.itemAt(index).widget()
        icons = {"ok": "✔", "warn": "•", "error": "✖"}
        label.setText("%s  %s" % (icons.get(level, "•"), text))
        label.setObjectName("rowOk" if level == "ok" else
                            "rowError" if level == "error" else "rowWarn")
        label.style().unpolish(label)
        label.style().polish(label)

    def _fill_start_models(self):
        needle = self.start_search.text().strip().lower()
        self.start_model.blockSignals(True)
        self.start_model.clear()
        for model in self.models:
            if not needle or needle in model["name"].lower() or needle in model["chip"].lower():
                self.start_model.addItem(model["name"], model["name"])
        self.start_model.blockSignals(False)
        self._start_filter = needle

    def refresh_start(self):
        if not self._ready:
            return
        p = self.profile
        if getattr(self, "_start_filter", None) != self.start_search.text().strip().lower():
            self._fill_start_models()
        index = self.start_model.findData(p.get("model", ""))
        self.start_model.setCurrentIndex(index if index >= 0 else 0)
        self.start_model.blockSignals(False)
        model = core.find_model(self.models, p.get("model", ""))
        if model:
            self.start_info.setText("שבב %s · מסך %s · מקש הדלקה: %s%s" % (
                model["chip"], model["lcd"], model["boot_key"],
                ("\n" + model["note"]) if model.get("note") else ""))
        else:
            self.start_info.setText("בחר דגם מהרשימה")

        workdir = pathlib.Path(p.get("workdir") or ".")
        firmware = workdir / (p.get("fdl") or "fpdoom.bin")
        games = core.scan_games(str(workdir)) if workdir.is_dir() else []
        spd = p.get("spd_dump") or ""
        spd_ok = bool(shutil.which(spd)) or pathlib.Path(spd).expanduser().is_file()
        server_ok = core.server_path(p).is_file()
        phones = core.phone_devices()

        if workdir.is_dir():
            resolved = workdir.resolve()
            folder_text = ("%s/%s" % (resolved.parent.name, resolved.name)
                           if resolved.parent.name else resolved.name) or str(resolved)
        else:
            folder_text = "לא קיימת. לחץ 'סדר הכול אוטומטית'"
        self._set_row(self.start_rows, "ok" if workdir.is_dir() else "error",
                      "תיקיית העבודה: %s" % folder_text, 0)
        self.start_rows.itemAt(0).widget().setToolTip(
            str(workdir.resolve()) if workdir.is_dir() else "")
        self._set_row(self.start_rows, "ok" if firmware.is_file() else "warn",
                      "קושחה %s: %s" % (firmware.name,
                                       "נמצאה" if firmware.is_file() else "לא נמצאה"), 1)
        self._set_row(self.start_rows, "ok" if games else "warn",
                      "קובץ משחק: %s" % (games[0]["name"] if games
                                       else "אין. הורד doom1.wad במסך 'המשחקים'"), 2)
        self._set_row(self.start_rows, "ok" if spd_ok else "warn",
                      "כלי spd_dump: %s" % ("נמצא" if spd_ok else "לא נמצא"), 3)
        self._set_row(self.start_rows, "ok" if server_ok else "warn",
                      "libc_server: %s" % ("נמצא" if server_ok else "לא נמצא"), 4)
        self._set_row(self.start_rows, "ok" if phones else "warn",
                      "טלפון בכבל USB: %s" % (phones[0] if phones
                                            else "לא זוהה. חבר את הטלפון לפני ההרצה"), 5)

        self.start_hint.setText(
            ("חבר את הטלפון בכבל USB, כבה אותו, והחזק את מקש ההדלקה (%s) בזמן הלחיצה."
             % model["boot_key"]) if model else
            "חבר את הטלפון בכבל USB והחזק את מקש ההדלקה בזמן הלחיצה.")

    def start_filter_models(self, _text):
        if not self._ready:
            return
        self._fill_start_models()
        self.refresh_start()

    def start_model_changed(self, index):
        if not self._ready or index < 0:
            return
        name = self.start_model.itemData(index)
        model = core.find_model(self.models, name)
        if model:
            core.apply_model(self.profile, model)
            self.sync_widgets()
            self.on_change()

    def start_play(self):
        self.on_change()
        self.auto_setup()
        problems = [text for level, text in core.diagnostics(self.profile)
                    if level in ("error", "warn") and "ללא סיבוב" not in text
                    and "הערת מכשיר" not in text]
        if problems:
            box = QMessageBox(self)
            box.setWindowTitle("חסרים דברים")
            box.setIcon(QMessageBox.Warning)
            box.setText("לא הכול מוכן להרצה:")
            box.setInformativeText("\n".join(problems) +
                                   "\n\nאפשר לנסות בכל זאת, או לחזור ולסדר.")
            try_anyway = box.addButton("נסה בכל זאת", QMessageBox.AcceptRole)
            box.addButton("חזור", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not try_anyway:
                return
            self.go(PAGE_START)
        self.run_commands()

    def toggle_simple(self, checked):
        self.profile["simple_mode"] = bool(checked)
        self._apply_simple(checked)
        core.save_profile(self.profile)
        if checked:
            self.go(PAGE_START)

    def _apply_simple(self, checked):
        for index, button in self.nav_buttons.items():
            button.setVisible(index == PAGE_START or not checked)
        if hasattr(self, "back_button"):
            self.back_button.setVisible(checked)
            self.back_button.setVisible(checked and self.stack.currentIndex() != PAGE_START)

    def auto_setup(self):
        notes = core.autodetect(self.profile)
        core.save_profile(self.profile)
        self.sync_widgets()
        self.refresh_command()
        self.refresh_games()
        self.refresh_device_info()
        self.refresh_side_state()
        self.refresh_diagnostics()
        self.refresh_start()
        for note in notes:
            self.append_log(note)
        if not notes:
            self.append_log("לא נמצאו שינויים אוטומטיים. השורות במסך 'התחלה' מציגות מה חסר.")
        return notes

    # ----------------------------------------------------------------- device
    def _page_device(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(h1("המכשיר שלך"))
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 6, 0)
        inner_layout.setSpacing(12)

        pick = card()
        pick_layout = QVBoxLayout(pick)
        pick_layout.setContentsMargins(18, 16, 18, 16)
        pick_layout.setSpacing(10)
        pick_layout.addWidget(hint("בחר דגם מהרשימה. אפשרויות המסך והמקשים ימולאו אוטומטית."))
        self.search = QLineEdit()
        self.search.setPlaceholderText("חיפוש דגם…")
        self.search.textChanged.connect(self.filter_models)
        self.model_box = QComboBox()
        self.model_box.setEditable(False)
        self.model_box.blockSignals(True)
        for model in self.models:
            self.model_box.addItem("%s  ·  %s" % (model["name"], model["chip"]))
        self.model_box.blockSignals(False)
        self.model_box.currentIndexChanged.connect(self.model_changed)
        model_row = QHBoxLayout()
        model_row.setSpacing(10)
        model_row.addWidget(self.search, 1)
        model_row.addWidget(self.model_box, 2)
        pick_layout.addLayout(model_row)

        info = QGridLayout()
        info.setHorizontalSpacing(26)
        info.setVerticalSpacing(4)
        self.chip_value = QLabel()
        self.lcd_value = QLabel()
        self.boot_value = QLabel()
        self.num_value = QLabel()
        for col, (title, widget) in enumerate(
                [("שבב", self.chip_value), ("מסך", self.lcd_value),
                 ("מקש הדלקה", self.boot_value), ("מספר ברשימה", self.num_value)]):
            box = QVBoxLayout()
            cap = QLabel(title)
            cap.setObjectName("cap")
            box.addWidget(cap)
            self._style_value(widget)
            box.addWidget(widget)
            info.addLayout(box, 0, col)
        info.setColumnStretch(4, 1)
        pick_layout.addLayout(info)
        self.device_note = QLabel()
        self.device_note.setObjectName("note")
        self.device_note.setWordWrap(True)
        pick_layout.addWidget(self.device_note)
        inner_layout.addWidget(pick)

        screen = card()
        screen_layout = QGridLayout(screen)
        screen_layout.setContentsMargins(18, 16, 18, 16)
        screen_layout.setHorizontalSpacing(18)
        screen_layout.setVerticalSpacing(10)

        self.bright_slider = QSlider(Qt.Horizontal)
        self.bright_slider.setRange(0, 100)
        self.bright_slider.valueChanged.connect(self.on_change)
        self.bright_spin = QSpinBox()
        self.bright_spin.setRange(0, 100)
        self.bright_spin.setSuffix(" %")
        self.bright_spin.valueChanged.connect(self.bright_slider.setValue)
        self.bright_slider.valueChanged.connect(self.bright_spin.setValue)

        self.rot_box = QComboBox()
        for text, value in ROTATIONS:
            self.rot_box.addItem(text, value)
        self.rot_box.currentIndexChanged.connect(self.on_change)

        self.key_rot_box = QComboBox()
        self.key_rot_box.addItem("כמו המסך", "")
        self.key_rot_box.addItem("בלי סיבוב", "0")
        for text, value in ROTATIONS[1:]:
            self.key_rot_box.addItem(text, value)
        self.key_rot_box.currentIndexChanged.connect(self.on_change)

        screen_layout.addWidget(QLabel("בהירות המסך"), 0, 0)
        screen_layout.addWidget(self.bright_slider, 0, 1)
        screen_layout.addWidget(self.bright_spin, 0, 2)
        screen_layout.addWidget(QLabel("סיבוב המסך"), 1, 0)
        screen_layout.addWidget(self.rot_box, 1, 1, 1, 2)
        screen_layout.addWidget(QLabel("סיבוב המקשים"), 2, 0)
        screen_layout.addWidget(self.key_rot_box, 2, 1, 1, 2)
        screen_layout.setColumnStretch(1, 1)
        inner_layout.addWidget(screen)

        inner_layout.addWidget(self._advanced())
        inner_layout.addStretch(1)
        layout.addWidget(scrollable(inner), 1)
        return page

    def _advanced(self):
        group = QGroupBox("אפשרויות מתקדמות")
        layout = QGridLayout(group)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setHorizontalSpacing(14)
        layout.setVerticalSpacing(6)

        self.fields = {}
        specs = [
            ("lcd_id", "מזהה מסך · lcd"), ("mac", "כיול מקשים · mac"),
            ("spi", "מסך SPI · spi"), ("spi_mode", "מצב SPI · spi_mode"),
            ("bl_extra", "תאורה אחורית · bl_extra"), ("gpio_data", "בקרת GPIO · gpio_data"),
            ("keyflags", "דגלי מקשים · keyflags"), ("keymap", "קובץ מקשים · keymap"),
            ("keyrows", "שורות מקשים · keyrows"), ("keycols", "עמודות מקשים · keycols"),
        ]
        for index, (key, title) in enumerate(specs):
            field = QLineEdit()
            field.setPlaceholderText("ריק = ברירת מחדל")
            field.setLayoutDirection(Qt.LeftToRight)
            field.editingFinished.connect(self.on_change)
            self.fields[key] = field
            layout.addWidget(QLabel(title), index // 2, (index % 2) * 2)
            layout.addWidget(field, index // 2, (index % 2) * 2 + 1)

        extra_row = len(specs) // 2
        self.extra_field = QLineEdit()
        self.extra_field.setPlaceholderText("למשל: --page_reset --keyrows 5")
        self.extra_field.setLayoutDirection(Qt.LeftToRight)
        self.extra_field.editingFinished.connect(self.on_change)
        layout.addWidget(QLabel("ארגומנטים חופשיים"), extra_row, 0)
        layout.addWidget(self.extra_field, extra_row, 1, 1, 3)

        row = extra_row + 1
        layout.setRowMinimumHeight(row, 30)
        layout.setRowMinimumHeight(row + 1, 30)
        self.gpio_check = QCheckBox("אתחול GPIO · gpio_init")
        self.gpio_check.toggled.connect(self.on_change)
        self.reset_check = QCheckBox("איפוס דף · page_reset")
        self.reset_check.toggled.connect(self.on_change)
        layout.addWidget(self.gpio_check, row, 0, 1, 2)
        layout.addWidget(self.reset_check, row, 2, 1, 2)

        self.charge_box = QComboBox()
        self.charge_box.blockSignals(True)
        for text, value in CHARGERS:
            self.charge_box.addItem(text, value)
        self.charge_box.blockSignals(False)
        self.charge_box.currentIndexChanged.connect(self.on_change)
        layout.addWidget(QLabel("מצב טעינה · charger"), row + 1, 0, 1, 2)
        layout.addWidget(self.charge_box, row + 1, 2, 1, 2)
        layout.setRowStretch(row + 2, 1)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(3, 1)
        return group

    # ------------------------------------------------------------------ games
    def _page_games(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(h1("המשחקים והתיקייה"))

        pick = card()
        pick_layout = QVBoxLayout(pick)
        pick_layout.setContentsMargins(18, 16, 18, 16)
        pick_layout.setSpacing(10)
        pick_layout.addWidget(QLabel("מה מריצים על הטלפון?"))
        self.app_box = QComboBox()
        self.app_box.blockSignals(True)
        for app in core.APPS:
            self.app_box.addItem(app["name"], app["id"])
        self.app_box.blockSignals(False)
        self.app_box.currentIndexChanged.connect(self.app_changed)
        pick_layout.addWidget(self.app_box)
        self.app_hint = hint("")
        pick_layout.addWidget(self.app_hint)

        args_row = QHBoxLayout()
        self.app_args = QLineEdit()
        self.app_args.setPlaceholderText("ארגומנטים למשחק, למשל: -timedemo demo1")
        self.app_args.setLayoutDirection(Qt.LeftToRight)
        self.app_args.editingFinished.connect(self.on_change)
        args_row.addWidget(QLabel("ארגומנטים"), 0)
        args_row.addWidget(self.app_args, 1)
        pick_layout.addLayout(args_row)
        layout.addWidget(pick)

        work = card()
        work_layout = QVBoxLayout(work)
        work_layout.setContentsMargins(18, 16, 18, 16)
        work_layout.setSpacing(10)
        work_layout.addWidget(QLabel("תיקיית העבודה (כאן נמצאים קובצי המשחק והקושחה)"))
        dir_row = QHBoxLayout()
        self.workdir_field = QLineEdit()
        self.workdir_field.setLayoutDirection(Qt.LeftToRight)
        self.workdir_field.editingFinished.connect(self.on_change)
        browse = QPushButton("בחירה…")
        browse.clicked.connect(self.choose_workdir)
        refresh = QPushButton("רענון")
        refresh.clicked.connect(self.refresh_games)
        dir_row.addWidget(self.workdir_field, 1)
        dir_row.addWidget(browse)
        dir_row.addWidget(refresh)
        work_layout.addLayout(dir_row)

        self.games_list = QListWidget()
        self.games_list.setMinimumHeight(140)
        work_layout.addWidget(self.games_list)

        download = QPushButton("הורדת doom1.wad (גרסת שיתוף חינמית)")
        download.clicked.connect(self.download_wad)
        work_layout.addWidget(download)
        layout.addWidget(work, 1)
        return page

    # -------------------------------------------------------------------- run
    def _page_run(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(h1("הרצה על הטלפון"))

        summary = card()
        summary_layout = QVBoxLayout(summary)
        summary_layout.setContentsMargins(18, 14, 18, 14)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        summary_layout.addWidget(self.summary_label)
        layout.addWidget(summary)

        layout.addWidget(QLabel("הפקודה שתרוץ (שלב 1: העברת הקושחה, שלב 2: המשחק)"))
        self.cmd_view = QPlainTextEdit()
        self.cmd_view.setReadOnly(True)
        self.cmd_view.setObjectName("code")
        self.cmd_view.setLayoutDirection(Qt.LeftToRight)
        self.cmd_view.setMinimumHeight(120)
        self.cmd_view.setMaximumHeight(180)
        layout.addWidget(self.cmd_view)

        buttons = QHBoxLayout()
        run = QPushButton("▶  הרצה")
        run.setObjectName("primary")
        run.clicked.connect(self.run_commands)
        stop = QPushButton("עצירה")
        stop.clicked.connect(self.stop_process)
        save = QPushButton("שמירת סקריפט")
        save.clicked.connect(self.save_script)
        copy = QPushButton("העתקה")
        copy.clicked.connect(self.copy_command)
        for widget in (run, stop, save, copy):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setObjectName("code")
        self.log_view.setLayoutDirection(Qt.LeftToRight)
        self.log_view.setPlaceholderText("פלט ההרצה יופיע כאן. חבר את הטלפון בכבל USB לפני ההרצה.")
        layout.addWidget(self.log_view, 1)
        return page

    # ------------------------------------------------------------------ tools
    def _page_tools(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(h1("בדיקות ונתיבי כלים"))

        paths = card()
        grid = QGridLayout(paths)
        grid.setContentsMargins(18, 16, 18, 16)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.path_fields = {}
        for row, (key, title) in enumerate([
                ("spd_dump", "נתיב ל-spd_dump"), ("server", "נתיב ל-libc_server"),
                ("fdl", "שם קובץ הקושחה"), ("nor_fdl", "קובץ FDL1"),
                ("nor_addr", "כתובת טעינה")]):
            field = QLineEdit()
            field.setLayoutDirection(Qt.LeftToRight)
            field.editingFinished.connect(self.on_change)
            self.path_fields[key] = field
            grid.addWidget(QLabel(title), row, 0)
            grid.addWidget(field, row, 1)
            if key == "spd_dump":
                button = QPushButton("בחירה…")
                button.clicked.connect(lambda: self.choose_path("spd_dump"))
                grid.addWidget(button, row, 2)
        grid.setColumnStretch(1, 1)
        layout.addWidget(paths)

        check = card()
        check_layout = QVBoxLayout(check)
        check_layout.setContentsMargins(18, 16, 18, 16)
        top = QHBoxLayout()
        top.addWidget(QLabel("מצב הפרויקט"))
        top.addStretch(1)
        again = QPushButton("בדיקה מחדש")
        again.clicked.connect(self.refresh_diagnostics)
        top.addWidget(again)
        check_layout.addLayout(top)
        self.diag_list = QListWidget()
        self.diag_list.setMinimumHeight(160)
        check_layout.addWidget(self.diag_list)
        layout.addWidget(check, 1)

        guide = card()
        guide_layout = QVBoxLayout(guide)
        guide_layout.setContentsMargins(18, 16, 18, 16)
        guide_layout.addWidget(QLabel("התקנה בארץ' לינוקס"))
        guide_layout.addWidget(hint(
            "התקנה פשוטה: sh install.sh\n"
            "או: sudo pacman -S python pyside6\n"
            "אם אין קושחה מוכנה: בנה את הפרויקט לפי README, או הורד fpdoom.bin מעמוד הגרסאות."))
        layout.addWidget(guide)
        return page

    # ----------------------------------------------------------------- wiring
    @staticmethod
    def _style_value(label):
        label.setObjectName("value")
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)

    def go(self, index):
        self.stack.setCurrentIndex(index)
        self.nav_group.button(index).setChecked(True)
        if index == PAGE_GAMES:
            self.refresh_games()
        if index == PAGE_TOOLS:
            self.refresh_diagnostics()
        if index == PAGE_START:
            self.refresh_start()
        if index == PAGE_RUN:
            self.refresh_command()
        if self.simple_check.isChecked() and index != PAGE_START:
            self.nav_group.button(PAGE_START).setChecked(True)
        self.back_button.setVisible(self.simple_check.isChecked() and index != PAGE_START)

    def filter_models(self, text):
        needle = text.strip().lower()
        self.model_box.blockSignals(True)
        self.model_box.clear()
        for model in self.models:
            if not needle or needle in model["name"].lower() or needle in model["chip"].lower():
                self.model_box.addItem("%s  ·  %s" % (model["name"], model["chip"]))
        self.model_box.blockSignals(False)
        current = self.profile.get("model", "")
        for index, model in enumerate(self._visible_models()):
            if model["name"] == current:
                self.model_box.setCurrentIndex(index)
                break

    def _visible_models(self):
        needle = self.search.text().strip().lower()
        return [m for m in self.models
                if not needle or needle in m["name"].lower() or needle in m["chip"].lower()]

    def model_changed(self, index):
        if not self._ready:
            return
        models = self._visible_models()
        if not (0 <= index < len(models)):
            return
        core.apply_model(self.profile, models[index])
        self.sync_widgets()
        self.on_change()

    def app_changed(self, index):
        if not self._ready:
            return
        app_id = self.app_box.itemData(index)
        self.profile["app"] = app_id
        self.on_change()

    def on_change(self):
        """Copy widget values into the profile, then refresh derived views."""
        if not self._ready or self._syncing:
            return
        p = self.profile
        p["brightness"] = self.bright_slider.value()
        p["rotate"] = self.rot_box.currentData()
        p["key_rotate"] = self.key_rot_box.currentData()
        for key, field in self.fields.items():
            p[key] = field.text().strip()
        p["extra_args"] = self.extra_field.text().strip()
        p["gpio_init"] = self.gpio_check.isChecked()
        p["page_reset"] = self.reset_check.isChecked()
        p["charger"] = self.charge_box.currentData()
        p["app"] = self.app_box.currentData()
        p["app_args"] = self.app_args.text()
        p["workdir"] = self.workdir_field.text().strip()
        for key, field in self.path_fields.items():
            p[key] = field.text().strip()
        core.save_profile(p)
        self.refresh_command()
        self.refresh_device_info()
        self.refresh_side_state()
        self.refresh_diagnostics()
        self.refresh_start()

    def sync_widgets(self):
        """Push profile values into widgets without triggering on_change."""
        was_ready, self._ready = self._ready, False
        self._syncing = True
        try:
            self._sync_widgets()
        finally:
            self._ready = was_ready
            self._syncing = False

    def _sync_widgets(self):
        p = self.profile
        self.model_box.blockSignals(True)
        self.bright_slider.blockSignals(True)
        self.bright_spin.blockSignals(True)
        self.bright_slider.setValue(int(p.get("brightness", 50)))
        self.bright_spin.setValue(int(p.get("brightness", 50)))
        self.bright_spin.blockSignals(False)
        for box, key, empty_label in ((self.rot_box, "rotate", None),
                                      (self.key_rot_box, "key_rotate", "כמו המסך")):
            value = p.get(key) or ""
            index = box.findData(value)
            box.setCurrentIndex(index if index >= 0 else 0)
        for key, field in self.fields.items():
            field.setText(p.get(key) or "")
        self.extra_field.setText(p.get("extra_args") or "")
        self.gpio_check.setChecked(bool(p.get("gpio_init")))
        self.reset_check.setChecked(bool(p.get("page_reset")))
        self.charge_box.setCurrentIndex(max(0, self.charge_box.findData(int(p.get("charger") or 0))))
        app_index = self.app_box.findData(p.get("app"))
        self.app_box.setCurrentIndex(app_index if app_index >= 0 else 0)
        self.app_args.setText(p.get("app_args") or "")
        self.workdir_field.setText(p.get("workdir") or "")
        for key, field in self.path_fields.items():
            field.setText(p.get(key) or "")
        name = p.get("model", "")
        for index, model in enumerate(self._visible_models()):
            if model["name"] == name:
                self.model_box.setCurrentIndex(index)
                break
        self.model_box.blockSignals(False)
        self.bright_slider.blockSignals(False)
        self.refresh_device_info()

    def refresh_all(self):
        self.sync_widgets()
        self.refresh_command()
        self.refresh_games()
        self.refresh_device_info()
        self.refresh_side_state()
        self.refresh_diagnostics()
        self.refresh_start()

    def refresh_device_info(self):
        p = self.profile
        self.chip_value.setText(p.get("chip", "—"))
        self.lcd_value.setText(p.get("lcd", "—"))
        self.boot_value.setText(p.get("boot_key", "—"))
        model = core.find_model(self.models, p.get("model", ""))
        self.num_value.setText(str(model["num"]) if model else "—")
        note = p.get("note") or ""
        self.device_note.setText(("הערה: " + note) if note else "")
        self.device_note.setVisible(bool(note))
        app = core.app_by_id(p.get("app"))
        self.app_hint.setText(app["about"])

    def refresh_side_state(self):
        app = core.app_by_id(self.profile.get("app"))
        games = core.scan_games(self.profile.get("workdir") or "")
        self.side_state.setText("%s\n%s\n%d קבצי משחק" % (
            self.profile.get("model", ""), app["name"], len(games)))

    def refresh_command(self):
        p = self.profile
        spd = " ".join(shlex.quote(x) for x in core.build_spd_command(p))
        launch = " ".join(shlex.quote(x) for x in core.build_launch_command(p))
        self.cmd_view.setPlainText(
            "cd %s\n\n%s\n\n%s" % (p.get("workdir") or ".", spd, launch))
        self.command_line.setText(launch)
        opts = " ".join(core.build_system_args(p))
        self.summary_label.setText("%s · %s · %s\nאפשרויות מערכת: %s" % (
            p.get("model", ""), p.get("chip", ""), p.get("lcd", ""), opts or "ברירת מחדל"))

    def refresh_games(self):
        workdir = self.profile.get("workdir") or ""
        self.games_list.clear()
        games = core.scan_games(workdir)
        for game in games:
            item = QListWidgetItem("%s   ·   %s" % (game["name"], core.human_size(game["size"])))
            self.games_list.addItem(item)
        if not games:
            self.games_list.addItem("לא נמצאו קובצי משחק בתיקייה. הורד את doom1.wad או העבר קובץ WAD.")
        self.refresh_side_state()

    def refresh_diagnostics(self):
        self.diag_list.clear()
        icons = {"ok": "✔", "warn": "•", "error": "✖"}
        for level, text in core.diagnostics(self.profile):
            item = QListWidgetItem("%s  %s" % (icons.get(level, "•"), text))
            self.diag_list.addItem(item)

    # ---------------------------------------------------------------- actions
    def choose_workdir(self):
        start = self.profile.get("workdir") or str(pathlib.Path.home())
        path = QFileDialog.getExistingDirectory(self, "בחירת תיקיית עבודה", start)
        if path:
            self.workdir_field.setText(path)
            self.profile["workdir"] = path
            self.on_change()
            self.refresh_games()

    def choose_path(self, key):
        path, _ = QFileDialog.getOpenFileName(self, "בחירת קובץ", str(pathlib.Path.home()))
        if path:
            self.path_fields[key].setText(path)
            self.on_change()

    def copy_command(self):
        QGuiApplication.clipboard().setText(self.cmd_view.toPlainText())

    def save_script(self):
        path, _ = QFileDialog.getSaveFileName(self, "שמירת סקריפט", "run-fpdoom.sh",
                                              "Shell script (*.sh)")
        if path:
            pathlib.Path(path).write_text(core.build_script(self.profile), encoding="utf-8")
            os.chmod(path, 0o755)

    def append_log(self, text):
        self.log_view.appendPlainText(text.rstrip())

    def _start_next(self):
        if not self.queue:
            self.append_log("— הסתיים —")
            return
        workdir, title, cmd = self.queue.pop(0)
        self.append_log("\n$ " + " ".join(shlex.quote(x) for x in cmd))
        self.process = QProcess(self)
        self.process.setWorkingDirectory(workdir)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read_output)
        self.process.finished.connect(self._step_done)
        self.process.errorOccurred.connect(self._process_error)
        self.process.start(cmd[0], cmd[1:])

    def _process_error(self, error):
        self.append_log("שגיאה בהפעלת התהליך (%s). בדוק שהקובץ קיים ושהנתיב נכון." % error)
        if error == QProcess.FailedToStart:
            self.queue = []

    def _read_output(self):
        if self.process:
            data = bytes(self.process.readAllStandardOutput()).decode("utf-8", "replace")
            if data:
                self.append_log(data)

    def _step_done(self, code, status):
        self.append_log("— שלב הסתיים (קוד %s) —" % code)
        if code == 0 or not self.queue:
            self._start_next()
        else:
            self.append_log("השלב נכשל. בדוק את החיבור והנתיבים.")
            self.queue = []

    def run_commands(self):
        if self.process and self.process.state() != QProcess.NotRunning:
            self.append_log("תהליך כבר רץ.")
            return
        self.go(PAGE_RUN)
        workdir = self.profile.get("workdir") or "."
        self.log_view.clear()
        self.queue = [
            (workdir, "קושחה", core.build_spd_command(self.profile)),
            (workdir, "משחק", core.build_launch_command(self.profile)),
        ]
        self._start_next()

    def stop_process(self):
        self.queue = []
        if self.process and self.process.state() != QProcess.NotRunning:
            self.process.kill()
            self.append_log("התהליך הופסק.")

    def download_wad(self):
        workdir = pathlib.Path(self.profile.get("workdir") or ".")
        if not workdir.is_dir():
            self.append_log("תיקיית העבודה לא קיימת: %s" % workdir)
            self.go(PAGE_RUN)
            return
        self.go(PAGE_RUN)
        self.log_view.clear()
        self.queue = [(str(workdir), "הורדה", core.wad_download_command(str(workdir)))]
        self._start_next()
        QTimer.singleShot(1500, self.refresh_games)

    def closeEvent(self, event):
        self.stop_process()
        core.save_profile(self.profile)
        super().closeEvent(event)


def pick_font(app):
    families = set(QFontDatabase.families())
    for name in ("Noto Sans Hebrew", "Rubik", "Assistant", "DejaVu Sans", "Cantarell", "Noto Sans"):
        if name in families:
            font = QFont(name, 10)
            app.setFont(font)
            return


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("FPDoom Studio")
    app.setApplicationDisplayName("FPDoom Studio")
    app.setLayoutDirection(Qt.RightToLeft)
    pick_font(app)
    qss = HERE / "style.qss"
    if qss.exists():
        app.setStyleSheet(qss.read_text(encoding="utf-8"))
    window = Studio()
    window.show()
    if "--page" in sys.argv:
        window.go(int(sys.argv[sys.argv.index("--page") + 1]))
    if "--screenshot" in sys.argv:
        out = sys.argv[sys.argv.index("--screenshot") + 1]
        QTimer.singleShot(900, lambda: (window.grab().save(out), app.quit()))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
