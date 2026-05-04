from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QTextEdit, QDialog, QScrollArea,
    QFrame, QStackedWidget, QComboBox, QCalendarWidget,
    QGridLayout
)
from PySide6.QtCore import Qt, QRect, QTimer, QDate
from PySide6.QtCharts import QChart, QChartView, QBarSeries, QBarSet, QBarCategoryAxis, QValueAxis
from PySide6.QtGui import QFont, QPainter, QColor, QBrush, QPen, QRadialGradient
from model import Workout, Exercise
from datetime import date
from collections import Counter
import requests
import math

# Server URL constant - shared across the view for HTTP requests (login, sentiment analysis)
SERVER_URL = "http://localhost:8000"

# Color palette - centralized so the entire app uses a consistent design system
BG_MAIN      = "#FFF8F0"
BG_CARD      = "#FFFFFF"
BG_INPUT     = "#FFF0E6"
TEXT_PRIMARY = "#1A1A2E"
TEXT_MUTED   = "#7A7A9A"
BORDER       = "#E8DDD0"
CORAL        = "#FF6B6B"
TURQ         = "#2EC4B6"
YELLOW       = "#FFBE0B"
PURPLE       = "#9B5DE5"
ORANGE       = "#FF9F43"
GREEN        = "#26de81"
WHITE        = "#FFFFFF"

# Muscle group definitions - each muscle has a unique color and emoji for visual distinction
MUSCLE_GROUPS = ["Chest", "Shoulders", "Triceps", "Back", "Biceps", "Legs"]
MUSCLE_META = {
    "Chest":     {"color": CORAL,  "emoji": "🔴"},
    "Shoulders": {"color": TURQ,   "emoji": "🔵"},
    "Triceps":   {"color": YELLOW, "emoji": "🟡"},
    "Back":      {"color": PURPLE, "emoji": "🟣"},
    "Biceps":    {"color": ORANGE, "emoji": "🟠"},
    "Legs":      {"color": GREEN,  "emoji": "🟢"},
}


# Helper: returns CSS for a gradient button (used everywhere for primary actions)
def grad_btn(c1, c2, tc="#FFFFFF"):
    return f"""
        QPushButton {{
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {c1},stop:1 {c2});
            color: {tc}; border: none; border-radius: 14px;
            font-size: 14px; font-weight: bold; padding: 10px 22px;
        }}
        QPushButton:hover {{
            background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {c2},stop:1 {c1});
        }}"""


# Helper: returns CSS for an outlined button (used for secondary actions)
def outline_btn(color):
    return f"""
        QPushButton {{
            background-color: transparent; color: {color};
            border: 2px solid {color}; border-radius: 12px;
            font-size: 13px; font-weight: bold; padding: 8px 16px;
        }}
        QPushButton:hover {{ background-color: {color}22; }}"""


# Helper: returns CSS for cancel buttons in dialogs
def cancel_style():
    return f"""
        QPushButton {{
            background-color: {BG_INPUT}; color: {TEXT_PRIMARY};
            border: 2px solid {BORDER}; border-radius: 12px;
            font-size: 13px; font-weight: bold; font-family: Georgia; padding: 8px 16px;
        }}
        QPushButton:hover {{ background-color: {BORDER}; }}"""


# Shared CSS for all input fields (text inputs, dropdowns) - keeps inputs visually consistent
INPUT_STYLE = f"""
    QLineEdit, QTextEdit, QComboBox {{
        background-color: {BG_INPUT}; border: 2px solid {BORDER};
        border-radius: 10px; padding: 8px 12px;
        color: {TEXT_PRIMARY}; font-size: 13px; font-family: Georgia;
    }}
    QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
        border: 2px solid {TURQ}; background-color: #FFFDF9;
    }}
    QComboBox::drop-down {{ border: none; padding-right: 8px; }}
    QComboBox QAbstractItemView {{
        background-color: {BG_CARD}; color: {TEXT_PRIMARY};
        selection-background-color: {TURQ}; selection-color: {WHITE};
        border: 1px solid {BORDER};
    }}"""


# Helper: creates a styled QLabel with optional bold, custom size, color, and alignment
def make_label(text, size=13, bold=False, color=TEXT_PRIMARY, align=None):
    lbl = QLabel(text)
    f = QFont("Georgia", size)
    if bold: f.setBold(True)
    lbl.setFont(f)
    lbl.setStyleSheet(f"color: {color}; background: transparent;")
    if align: lbl.setAlignment(align)
    return lbl


# Generic confirmation dialog (used for delete confirmations) - returns True if user confirmed
def confirm_dialog(parent, title, message, emoji="🗑️"):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.setFixedSize(360, 170)
    d.setStyleSheet(f"background-color: {BG_CARD};")
    lay = QVBoxLayout(d)
    lay.setContentsMargins(28, 24, 28, 24)
    lay.setSpacing(20)

    msg = QLabel(f"{emoji}  {message}")
    msg.setFont(QFont("Georgia", 14, QFont.Weight.Bold))
    msg.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
    msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(msg)

    # Two-button row: Cancel and Delete
    row = QHBoxLayout(); row.setSpacing(12)
    cb = QPushButton("Cancel"); cb.setStyleSheet(cancel_style()); cb.setFixedHeight(42)
    cb.clicked.connect(d.reject)
    db = QPushButton(f"{emoji}  Delete"); db.setStyleSheet(grad_btn(CORAL, PURPLE)); db.setFixedHeight(42)
    db.clicked.connect(d.accept)
    row.addWidget(cb); row.addWidget(db)
    lay.addLayout(row)
    return d.exec()


# Generic info/success/error dialog with single OK button
def info_dialog(parent, title, message, color=TURQ, emoji="✅"):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.setFixedSize(360, 170)
    d.setStyleSheet(f"background-color: {BG_CARD};")
    lay = QVBoxLayout(d)
    lay.setContentsMargins(28, 24, 28, 24)
    lay.setSpacing(20)

    msg = QLabel(f"{emoji}  {message}")
    msg.setFont(QFont("Georgia", 14, QFont.Weight.Bold))
    msg.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
    msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
    msg.setWordWrap(True)
    lay.addWidget(msg)

    ok = QPushButton("OK"); ok.setStyleSheet(grad_btn(color, PURPLE)); ok.setFixedHeight(42)
    ok.clicked.connect(d.accept)
    lay.addWidget(ok)
    d.exec()


# Generic input dialog that prompts user for text - returns (text, was_submitted)
def input_dialog(parent, title, prompt, emoji="💾"):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.setFixedSize(380, 200)
    d.setStyleSheet(f"background-color: {BG_CARD};")
    lay = QVBoxLayout(d)
    lay.setContentsMargins(28, 24, 28, 24)
    lay.setSpacing(16)

    lbl = QLabel(f"{emoji}  {prompt}")
    lbl.setFont(QFont("Georgia", 14, QFont.Weight.Bold))
    lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; background: transparent;")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(lbl)

    # Text input field with custom styling for emphasis
    ti = QLineEdit()
    ti.setPlaceholderText("Type here...")
    ti.setFixedHeight(44)
    ti.setStyleSheet(f"""
        QLineEdit {{
            background-color: {BG_INPUT}; border: 2px solid {TURQ};
            border-radius: 10px; padding: 8px 12px;
            color: {TEXT_PRIMARY}; font-size: 14px; font-family: Georgia; font-weight: bold;
        }}
        QLineEdit:focus {{ border: 2px solid {PURPLE}; background-color: #FFFDF9; }}""")
    lay.addWidget(ti)

    # Cancel/Save buttons - Enter key also triggers Save
    row = QHBoxLayout(); row.setSpacing(12)
    cb = QPushButton("Cancel"); cb.setStyleSheet(cancel_style()); cb.setFixedHeight(42)
    cb.clicked.connect(d.reject)
    sb = QPushButton(f"{emoji}  Save"); sb.setStyleSheet(grad_btn(TURQ, PURPLE)); sb.setFixedHeight(42)
    sb.clicked.connect(d.accept)
    ti.returnPressed.connect(d.accept)
    row.addWidget(cb); row.addWidget(sb)
    lay.addLayout(row)

    if d.exec(): return ti.text().strip(), True
    return "", False


# Animated gradient background with floating colored blobs - adds visual flair to the home page
class GradientBackground(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        # Make this widget non-interactive and non-painting its own background
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        # Timer drives the animation - updates phase every 50ms
        self._timer = QTimer(self); self._timer.timeout.connect(self._tick); self._timer.start(50)

    def _tick(self): self._phase += 0.012; self.update()

    # Custom paint event - draws 5 animated radial gradient blobs that float around
    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ph = self._phase; w = self.width(); h = self.height()
        blobs = [
            (0.2+0.15*math.sin(ph),       0.2+0.1*math.cos(ph*0.7),  QColor(255,107,107,28)),
            (0.75+0.12*math.cos(ph*0.9),  0.3+0.12*math.sin(ph*1.1), QColor(46,196,182,22)),
            (0.5+0.1*math.sin(ph*1.3),    0.65+0.12*math.cos(ph*0.8),QColor(155,93,229,20)),
            (0.15+0.1*math.cos(ph*1.1),   0.75+0.1*math.sin(ph*0.6), QColor(255,190,11,22)),
            (0.85+0.08*math.sin(ph*0.7),  0.8+0.08*math.cos(ph*1.2), QColor(38,222,129,18)),
        ]
        for bx,by,color in blobs:
            cx=int(bx*w); cy=int(by*h); r=int(min(w,h)*0.38)
            g=QRadialGradient(cx,cy,r); g.setColorAt(0,color); g.setColorAt(1,QColor(255,248,240,0))
            p.setBrush(QBrush(g)); p.setPen(QPen(Qt.PenStyle.NoPen))
            p.drawEllipse(cx-r,cy-r,r*2,r*2)
        p.end()


# Statistics card with pulsing glow effect - used on the home page dashboard
class GlowStatCard(QFrame):
    def __init__(self, title, value, emoji, accent):
        super().__init__()
        self._accent = accent; self._glow = 0.0; self._glow_dir = 1
        self.setFixedHeight(130)
        self.setStyleSheet("QFrame { background-color: rgba(255,255,255,210); border: none; border-radius: 20px; }")
        # Timer drives the pulsing glow animation
        t = QTimer(self); t.timeout.connect(self._pulse); t.start(40)

        # Build the card layout: emoji on top, big value, then title at bottom
        lay = QVBoxLayout(self); lay.setContentsMargins(20,16,20,16); lay.setSpacing(4)
        top = QHBoxLayout()
        el = QLabel(emoji); el.setFont(QFont("Arial",26)); el.setStyleSheet("background:transparent;border:none;")
        top.addWidget(el); top.addStretch(); lay.addLayout(top)
        self.val = QLabel(value); self.val.setFont(QFont("Georgia",22,QFont.Weight.Bold))
        self.val.setStyleSheet(f"color:{accent};background:transparent;border:none;"); lay.addWidget(self.val)
        tl = QLabel(title); tl.setFont(QFont("Georgia",11))
        tl.setStyleSheet(f"color:{TEXT_MUTED};background:transparent;border:none;"); lay.addWidget(tl)

    # Animation tick - oscillates the glow value between 0 and 1
    def _pulse(self):
        self._glow += 0.04*self._glow_dir
        if self._glow>=1.0: self._glow_dir=-1
        elif self._glow<=0.0: self._glow_dir=1
        self.update()

    # Custom paint - draws layered translucent halos around the card for the glow effect
    def paintEvent(self, event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=QColor(self._accent); c.setAlpha(int(18+self._glow*28))
        for i in range(3,0,-1):
            ex=i*4; r=QRect(-ex,-ex,self.width()+ex*2,self.height()+ex*2)
            p.setBrush(QBrush(c)); p.setPen(QPen(Qt.PenStyle.NoPen)); p.drawRoundedRect(r,22,22)
        p.end(); super().paintEvent(event)

    def update_value(self, v): self.val.setText(v)


# Single exercise row used inside the workout wizard and edit dialogs
class ExerciseCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._accent = TURQ; self._build(); self._apply_style()

    # Build the row layout: name input, muscle dropdown, sets/reps/weight, and a remove button
    def _build(self):
        lay = QHBoxLayout(self); lay.setContentsMargins(18,10,12,10); lay.setSpacing(10)
        self.name_input = QLineEdit(); self.name_input.setPlaceholderText("Exercise name"); self.name_input.setStyleSheet(INPUT_STYLE)
        self.muscle_combo = QComboBox(); self.muscle_combo.addItems(MUSCLE_GROUPS)
        self.muscle_combo.setStyleSheet(INPUT_STYLE); self.muscle_combo.setFixedWidth(130)
        # Update the left border color whenever muscle group changes
        self.muscle_combo.currentTextChanged.connect(self._muscle_changed)
        self.sets_input = QLineEdit(); self.sets_input.setPlaceholderText("Sets"); self.sets_input.setStyleSheet(INPUT_STYLE); self.sets_input.setFixedWidth(58)
        self.reps_input = QLineEdit(); self.reps_input.setPlaceholderText("Reps"); self.reps_input.setStyleSheet(INPUT_STYLE); self.reps_input.setFixedWidth(58)
        self.weight_input = QLineEdit(); self.weight_input.setPlaceholderText("kg"); self.weight_input.setStyleSheet(INPUT_STYLE); self.weight_input.setFixedWidth(68)
        self.remove_btn = QPushButton("🗑️"); self.remove_btn.setFixedSize(36,36)
        self.remove_btn.setFont(QFont("Arial",16))
        self.remove_btn.setStyleSheet(f"""QPushButton {{ background:transparent; border:none; font-size:18px; }}
            QPushButton:hover {{ background:{CORAL}22; border-radius:8px; }}""")
        lay.addWidget(self.name_input,2); lay.addWidget(self.muscle_combo)
        lay.addWidget(self.sets_input); lay.addWidget(self.reps_input)
        lay.addWidget(self.weight_input); lay.addWidget(self.remove_btn)

    # Update the accent color when the user picks a different muscle group
    def _muscle_changed(self, m):
        self._accent = MUSCLE_META.get(m,{}).get("color", TURQ); self._apply_style()

    # Apply the current accent color as a left border (visual cue per muscle group)
    def _apply_style(self):
        self.setStyleSheet(f"""QFrame {{ background-color:{BG_CARD};
            border-top:none; border-right:none; border-bottom:none;
            border-left:5px solid {self._accent}; border-radius:0px; }}""")

    # Get the data from the inputs as a dict (raw string values, not yet converted)
    def get_data(self):
        return {"name":self.name_input.text().strip(),"muscle_group":self.muscle_combo.currentText(),
                "sets":self.sets_input.text().strip(),"reps":self.reps_input.text().strip(),
                "weight":self.weight_input.text().strip()}

    # Pre-fill the inputs (used when editing an existing workout)
    def set_data(self, d):
        self.name_input.setText(d.get("name",""))
        idx=self.muscle_combo.findText(d.get("muscle_group","Chest"))
        if idx>=0: self.muscle_combo.setCurrentIndex(idx)
        self.sets_input.setText(str(d.get("sets",""))); self.reps_input.setText(str(d.get("reps","")))
        self.weight_input.setText(str(d.get("weight","")))

    # Validation: all four required fields must be filled in
    def is_valid(self):
        d=self.get_data(); return all([d["name"],d["sets"],d["reps"],d["weight"]])


# Save button with animated loading state - currently used as a regular button
class RippleSaveButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__("💾   Save Workout", parent)
        self._state="idle"; self._pulse=0.0; self._dir=1
        # Timer for the "done" state - resets the button after showing success
        self._done=QTimer(self); self._done.setSingleShot(True); self._done.timeout.connect(self._reset)
        # Timer for the pulsing animation while saving
        self._anim=QTimer(self); self._anim.timeout.connect(self._tick)
        self.setFixedHeight(58); self.setFont(QFont("Georgia",16,QFont.Weight.Bold)); self._idle()

    # Default appearance - gradient from turquoise to purple
    def _idle(self):
        self.setText("💾   Save Workout")
        self.setStyleSheet(f"""QPushButton {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {TURQ},stop:1 {PURPLE});
            color:white; border:none; border-radius:16px; font-size:16px; font-weight:bold; font-family:Georgia; }}
            QPushButton:hover {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {PURPLE},stop:1 {TURQ}); }}""")

    # Switches the button to "saving" state with animated pulse
    def start_saving(self):
        if self._state!="idle": return
        self._state="pulsing"; self._anim.start(30)
        self.setText("⏳   Saving..."); self.setEnabled(False)

    # Switches the button to "done" state with green color, then auto-resets after 1.8s
    def finish_saving(self):
        self._anim.stop(); self._state="done"; self.setText("✅   Saved! 💪")
        self.setStyleSheet(f"""QPushButton {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {GREEN},stop:1 {TURQ});
            color:white; border:none; border-radius:16px; font-size:16px; font-weight:bold; font-family:Georgia; }}""")
        self._done.start(1800)

    # Animation tick - oscillates the text alpha to create a pulsing effect
    def _tick(self):
        self._pulse+=0.07*self._dir
        if self._pulse>=1.0: self._dir=-1
        elif self._pulse<=0.0: self._dir=1
        a=int(180+self._pulse*75)
        self.setStyleSheet(f"""QPushButton {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {TURQ},stop:1 {PURPLE});
            color:rgba(255,255,255,{a}); border:none; border-radius:16px;
            font-size:16px; font-weight:bold; font-family:Georgia; }}""")

    def _reset(self): self._state="idle"; self.setEnabled(True); self._idle()


# 3-step wizard for logging a new workout (date -> exercises -> notes & save)
class WorkoutWizardDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Log Workout")
        self.setMinimumSize(720, 580)
        self.setStyleSheet(f"background-color: {BG_MAIN};")
        self.exercise_cards = []
        self._step = 0
        self._build()

    # Builds the overall structure: tabs at top, stacked pages in middle, navigation at bottom
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Step tabs across the top - clickable to jump between steps
        top = QWidget()
        top.setFixedHeight(64)
        top.setStyleSheet(f"background-color:{BG_CARD}; border-bottom:2px solid {BORDER};")
        top_lay = QHBoxLayout(top)
        top_lay.setContentsMargins(0, 0, 0, 0)
        top_lay.setSpacing(0)
        self._step_btns = []
        for i, (label, color) in enumerate([("① When & What", TURQ), ("② Exercises", CORAL), ("③ Notes & Save", PURPLE)]):
            btn = QPushButton(label)
            btn.setFont(QFont("Georgia", 13, QFont.Weight.Bold))
            btn.setFixedHeight(64)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, idx=i: self._go(idx))
            self._step_btns.append((btn, color))
            top_lay.addWidget(btn, 1)
        outer.addWidget(top)

        # Stacked pages - one widget per wizard step
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"background-color: {BG_MAIN};")
        outer.addWidget(self._stack, 1)
        self._stack.addWidget(self._page1())
        self._stack.addWidget(self._page2())
        self._stack.addWidget(self._page3())

        # Bottom navigation: Back / Next / Save buttons
        bot = QWidget()
        bot.setFixedHeight(70)
        bot.setStyleSheet(f"background-color:{BG_CARD}; border-top:2px solid {BORDER};")
        bot_lay = QHBoxLayout(bot)
        bot_lay.setContentsMargins(24, 12, 24, 12)
        bot_lay.setSpacing(12)

        self._back_btn = QPushButton("← Back")
        self._back_btn.setStyleSheet(cancel_style())
        self._back_btn.setFixedHeight(46)
        self._back_btn.clicked.connect(lambda: self._go(self._step - 1))

        self._next_btn = QPushButton("Next →")
        self._next_btn.setStyleSheet(grad_btn(TURQ, PURPLE))
        self._next_btn.setFixedHeight(46)
        self._next_btn.clicked.connect(lambda: self._go(self._step + 1))

        self._save_btn = RippleSaveButton()
        self._save_btn.setFixedHeight(46)
        self._save_btn.clicked.connect(self.accept)

        bot_lay.addWidget(self._back_btn)
        bot_lay.addStretch()
        bot_lay.addWidget(self._next_btn)
        bot_lay.addWidget(self._save_btn)
        outer.addWidget(bot)

        # Start on the first page
        self._go(0)

    # Page 1: pick the workout date using a large inline calendar
    def _page1(self):
        w = QWidget(); w.setStyleSheet(f"background-color:{BG_MAIN};")
        lay = QVBoxLayout(w); lay.setContentsMargins(40,32,40,32); lay.setSpacing(20)

        lay.addWidget(make_label("📅  Pick your training date", 18, bold=True, color=TURQ,
                                  align=Qt.AlignmentFlag.AlignCenter))

        # Selected date displayed in a styled gradient banner above the calendar
        self._selected_date_lbl = QLabel()
        self._selected_date_lbl.setFont(QFont("Georgia", 15, QFont.Weight.Bold))
        self._selected_date_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._selected_date_lbl.setStyleSheet(f"""
            QLabel {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {TURQ},stop:1 {PURPLE});
                color: white; border-radius: 12px; padding: 10px 24px;
            }}""")
        lay.addWidget(self._selected_date_lbl)

        # Big inline calendar widget - default selection is today
        self._cal = QCalendarWidget()
        self._cal.setGridVisible(False)
        self._cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        self._cal.setSelectedDate(QDate.currentDate())
        self._selected_date = date.today().isoformat()
        self._update_date_label(date.today())
        self._cal.clicked.connect(self._on_cal_date_picked)
        self._cal.setMinimumSize(520, 360)
        self._cal.setMaximumSize(620, 420)
        self._cal.setStyleSheet(f"""
            QCalendarWidget QWidget {{
                background-color: {BG_CARD};
                color: {TEXT_PRIMARY};
                font-family: Georgia;
                font-size: 13px;
            }}
            QCalendarWidget QAbstractItemView:enabled {{
                background-color: {BG_CARD};
                color: {TEXT_PRIMARY};
                selection-background-color: {TURQ};
                selection-color: white;
                border: none;
                font-size: 14px;
            }}
            QCalendarWidget QAbstractItemView:disabled {{
                color: {TEXT_MUTED};
            }}
            QCalendarWidget QToolButton {{
                background-color: {BG_INPUT};
                color: {TEXT_PRIMARY};
                border: none;
                border-radius: 8px;
                padding: 6px 14px;
                font-family: Georgia;
                font-size: 13px;
                font-weight: bold;
            }}
            QCalendarWidget QToolButton:hover {{
                background-color: {TURQ};
                color: white;
            }}
            QCalendarWidget QSpinBox {{
                background-color: {BG_INPUT};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER};
                border-radius: 6px;
                padding: 2px 6px;
                font-family: Georgia;
            }}
            QCalendarWidget QWidget#qt_calendar_navigationbar {{
                background-color: {BG_INPUT};
                border-radius: 10px;
                padding: 6px;
                margin-bottom: 4px;
            }}
            QCalendarWidget QTableView {{
                background-color: {BG_CARD};
                border: none;
                selection-background-color: {TURQ};
            }}
        """)

        # Center the calendar horizontally
        cal_row = QHBoxLayout()
        cal_row.addStretch()
        cal_row.addWidget(self._cal)
        cal_row.addStretch()
        lay.addLayout(cal_row)
        lay.addStretch()
        return w

    # Date picker callback - updates the stored date and the display label
    def _on_cal_date_picked(self, qdate):
        self._selected_date = qdate.toString("yyyy-MM-dd")
        d = date.fromisoformat(self._selected_date)
        self._update_date_label(d)

    # Updates the gradient banner above the calendar with the formatted date
    def _update_date_label(self, d):
        self._selected_date_lbl.setText(f"📅  {d.strftime('%A, %B %d %Y')}")

    # Page 2: list of exercise cards with an "Add Exercise" button
    def _page2(self):
        w = QWidget(); w.setStyleSheet(f"background-color:{BG_MAIN};")
        lay = QVBoxLayout(w); lay.setContentsMargins(32,28,32,28); lay.setSpacing(14)
        lay.addWidget(make_label("🏋️  Log your exercises", 18, bold=True, color=CORAL))
        lay.addWidget(make_label("Add each exercise — name, muscle, sets, reps and weight.", 13, color=TEXT_MUTED))

        # Header row showing column titles above the exercise cards
        hdr = QHBoxLayout(); hdr.setContentsMargins(18,0,12,0); hdr.setSpacing(10)
        for txt, stretch, width in [("Exercise name",2,None),("Muscle",0,130),("Sets",0,58),("Reps",0,58),("kg",0,68),("",0,36)]:
            lbl = make_label(txt, 11, color=TEXT_MUTED)
            if stretch: hdr.addWidget(lbl, stretch)
            else:
                if width: lbl.setFixedWidth(width)
                hdr.addWidget(lbl)
        lay.addLayout(hdr)

        # Scrollable container that holds all the exercise cards
        self._cards_widget = QWidget(); self._cards_widget.setStyleSheet(f"background-color:{BG_MAIN};")
        self._cards_lay = QVBoxLayout(self._cards_widget); self._cards_lay.setSpacing(8); self._cards_lay.setContentsMargins(0,0,0,0)
        cards_scroll = QScrollArea(); cards_scroll.setWidgetResizable(True); cards_scroll.setStyleSheet("border:none;")
        cards_scroll.setWidget(self._cards_widget)
        lay.addWidget(cards_scroll, 1)

        # "Add Exercise" button at the bottom adds a new empty card
        add_btn = QPushButton("＋  Add Exercise")
        add_btn.setStyleSheet(outline_btn(CORAL)); add_btn.setFixedHeight(42)
        add_btn.clicked.connect(self._add_card)
        lay.addWidget(add_btn)

        # Always start with one empty card
        self._add_card()
        return w

    # Page 3: notes textarea and a summary of what's about to be saved
    def _page3(self):
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setStyleSheet("border:none;")
        w = QWidget(); w.setStyleSheet(f"background-color:{BG_MAIN};")
        lay = QVBoxLayout(w); lay.setContentsMargins(32,28,32,28); lay.setSpacing(18)
        lay.addWidget(make_label("📝  Any notes?", 18, bold=True, color=PURPLE))
        lay.addWidget(make_label("How did it feel? PRs, pain, things to remember?", 13, color=TEXT_MUTED))

        # Multi-line text input for notes - the AI uses this for sentiment analysis
        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("e.g. Felt strong today, hit a new squat PR of 120kg!")
        self.notes_input.setStyleSheet(INPUT_STYLE); self.notes_input.setFixedHeight(140)
        lay.addWidget(self.notes_input)

        # Summary section - filled in dynamically when user navigates to this page
        lay.addWidget(make_label("✅  Review & Save", 16, bold=True, color=GREEN))
        self._summary_lbl = make_label("", 13, color=TEXT_MUTED); self._summary_lbl.setWordWrap(True)
        lay.addWidget(self._summary_lbl)
        lay.addStretch()
        scroll.setWidget(w)
        return scroll

    # Navigate to a specific step - updates the visible page, tab styles, and bottom buttons
    def _go(self, idx):
        if idx < 0 or idx > 2: return
        self._step = idx
        self._stack.setCurrentIndex(idx)
        if idx == 2: self._refresh_summary()

        # Update tab button styles based on current step (active / completed / upcoming)
        colors = [TURQ, CORAL, PURPLE]
        for i, (btn, color) in enumerate(self._step_btns):
            if i == idx:
                btn.setStyleSheet(f"""QPushButton {{
                    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {color},stop:1 {color}CC);
                    color:white; border:none; border-bottom:3px solid white;
                    font-size:13px; font-weight:bold; font-family:Georgia; }}""")
            elif i < idx:
                btn.setStyleSheet(f"""QPushButton {{
                    background-color:{color}22; color:{color}; border:none;
                    font-size:13px; font-weight:bold; font-family:Georgia; }}
                    QPushButton:hover {{ background-color:{color}33; }}""")
            else:
                btn.setStyleSheet(f"""QPushButton {{
                    background-color:transparent; color:{TEXT_MUTED}; border:none;
                    font-size:13px; font-family:Georgia; }}
                    QPushButton:hover {{ background-color:{color}18; color:{color}; }}""")

        # Show/hide bottom buttons based on current step
        self._back_btn.setVisible(idx > 0)
        self._next_btn.setVisible(idx < 2)
        self._save_btn.setVisible(idx == 2)

    # Updates the summary label on page 3 with the current selection summary
    def _refresh_summary(self):
        exs = self.get_exercises()
        muscles = list({e["muscle_group"] for e in exs})
        self._summary_lbl.setText(
            f"Date: {self._selected_date}  •  {len(exs)} exercise(s)  •  "
            f"Muscles: {', '.join(muscles) if muscles else '—'}")

    # Add a new exercise card to the list
    def _add_card(self):
        card = ExerciseCard()
        card.remove_btn.clicked.connect(lambda: self._remove_card(card))
        self.exercise_cards.append(card)
        self._cards_lay.addWidget(card)

    # Remove an exercise card (but keep at least one card)
    def _remove_card(self, card):
        if len(self.exercise_cards) <= 1: return
        self.exercise_cards.remove(card); card.deleteLater()

    # Public getters used by the parent (HomePage) to retrieve the form data
    def get_exercises(self): return [c.get_data() for c in self.exercise_cards if c.is_valid()]
    def get_date(self): return self._selected_date
    def get_notes(self): return self.notes_input.toPlainText().strip()


# Bar chart showing volume per muscle group - uses Qt's official QtCharts module
class MuscleBarChart(QChartView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(180)
        self.setStyleSheet(f"background-color:{BG_CARD}; border-radius:14px;")

        # Configure the chart appearance and behavior
        self._chart = QChart()
        self._chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)
        self._chart.setBackgroundBrush(QBrush(QColor(BG_CARD)))
        self._chart.setBackgroundRoundness(14)
        self._chart.legend().setVisible(False)
        self._chart.setTitle("Muscle Group Volume")
        self._chart.setTitleFont(QFont("Georgia", 12, QFont.Weight.Bold))
        self.setChart(self._chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Update the chart with new data - data is a dict {muscle_name: count}
    def set_data(self, data):
        # Clear any previous series and axes before redrawing
        self._chart.removeAllSeries()
        for ax in self._chart.axes():
            self._chart.removeAxis(ax)
        if not data:
            self._chart.setTitle("No workout data yet")
            return
        self._chart.setTitle("")

        # Create one QBarSet per muscle so each bar gets its own color and label
        bar_series = QBarSeries()
        categories = list(data.keys())
        for muscle, count in data.items():
            bar_set = QBarSet(muscle)
            color = QColor(MUSCLE_META.get(muscle, {}).get("color", CORAL))
            bar_set.setColor(color)
            bar_set.setLabelColor(QColor(TEXT_PRIMARY))
            # Pad with zeros for other positions so bars align correctly on the X-axis
            for cat in categories:
                bar_set.append(count if cat == muscle else 0)
            bar_series.append(bar_set)
        bar_series.setLabelsVisible(True)
        bar_series.setLabelsPosition(QBarSeries.LabelsPosition.LabelsOutsideEnd)
        self._chart.addSeries(bar_series)

        # X-axis: muscle group names
        axis_x = QBarCategoryAxis()
        axis_x.append(categories)
        axis_x.setLabelsFont(QFont("Georgia", 10))
        self._chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        bar_series.attachAxis(axis_x)

        # Y-axis: integer count of exercises, scaled to max value + 1
        axis_y = QValueAxis()
        axis_y.setRange(0, max(data.values()) + 1)
        axis_y.setLabelFormat("%d")
        axis_y.setLabelsFont(QFont("Georgia", 10))
        self._chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        bar_series.attachAxis(axis_y)


# Dialog for editing an existing workout - has 2 tabs (Date / Exercises & Notes)
class EditWorkoutDialog(QDialog):
    def __init__(self, workout, parent=None):
        super().__init__(parent)
        self.workout = workout
        self.setWindowTitle("Edit Workout"); self.setMinimumSize(740, 580)
        self.setStyleSheet(f"background-color:{BG_MAIN}; color:{TEXT_PRIMARY};")
        self.exercise_cards = []; self._build()

    def _build(self):
        outer = QVBoxLayout(self); outer.setSpacing(0); outer.setContentsMargins(0,0,0,0)

        # Top tab bar with two tabs - Date and Exercises & Notes
        tab_bar = QWidget(); tab_bar.setFixedHeight(56)
        tab_bar.setStyleSheet(f"background-color:{BG_CARD}; border-bottom:2px solid {BORDER};")
        tb_lay = QHBoxLayout(tab_bar); tb_lay.setContentsMargins(0,0,0,0); tb_lay.setSpacing(0)
        self._tab_date_btn = QPushButton("📅  Date")
        self._tab_exer_btn = QPushButton("🏋️  Exercises & Notes")
        for btn, color in [(self._tab_date_btn, TURQ), (self._tab_exer_btn, CORAL)]:
            btn.setFixedHeight(56); btn.setFont(QFont("Georgia",13,QFont.Weight.Bold))
            btn.setStyleSheet(f"""QPushButton {{ background:transparent; color:{TEXT_MUTED};
                border:none; font-size:13px; font-family:Georgia; }}
                QPushButton:hover {{ background:{color}18; color:{color}; }}""")
            tb_lay.addWidget(btn, 1)
        outer.addWidget(tab_bar)

        # Stacked panels - one per tab
        self._edit_stack = QStackedWidget()
        self._edit_stack.setStyleSheet(f"background-color:{BG_MAIN};")
        outer.addWidget(self._edit_stack, 1)

        # Panel 0 - Date tab with a calendar widget
        date_panel = QWidget(); date_panel.setStyleSheet(f"background-color:{BG_MAIN};")
        dp_lay = QVBoxLayout(date_panel); dp_lay.setContentsMargins(32,24,32,24); dp_lay.setSpacing(16)
        dp_lay.addWidget(make_label("📅  Edit workout date", 16, bold=True, color=TURQ))

        # Banner showing the currently selected date
        self._edit_date_lbl = QLabel()
        self._edit_date_lbl.setFont(QFont("Georgia",14,QFont.Weight.Bold))
        self._edit_date_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._edit_date_lbl.setStyleSheet(f"""QLabel {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {TURQ},stop:1 {PURPLE});
            color:white; border-radius:12px; padding:10px 24px; }}""")
        dp_lay.addWidget(self._edit_date_lbl)

        # Calendar widget initialized to the workout's existing date
        self._edit_cal = QCalendarWidget()
        self._edit_cal.setGridVisible(False)
        self._edit_cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        try:
            qd = QDate.fromString(self.workout.date, "yyyy-MM-dd")
            self._edit_cal.setSelectedDate(qd)
        except:
            self._edit_cal.setSelectedDate(QDate.currentDate())
        self._edit_date = self.workout.date
        self._refresh_edit_date_lbl()
        self._edit_cal.clicked.connect(self._on_edit_date_picked)
        self._edit_cal.setMinimumSize(480, 340); self._edit_cal.setMaximumSize(600, 400)
        self._edit_cal.setStyleSheet(f"""
            QCalendarWidget QWidget {{ background-color:{BG_CARD}; color:{TEXT_PRIMARY}; font-family:Georgia; font-size:13px; }}
            QCalendarWidget QAbstractItemView:enabled {{ background-color:{BG_CARD}; color:{TEXT_PRIMARY};
                selection-background-color:{TURQ}; selection-color:white; border:none; font-size:14px; }}
            QCalendarWidget QAbstractItemView:disabled {{ color:{TEXT_MUTED}; }}
            QCalendarWidget QToolButton {{ background-color:{BG_INPUT}; color:{TEXT_PRIMARY}; border:none;
                border-radius:8px; padding:6px 14px; font-family:Georgia; font-size:13px; font-weight:bold; }}
            QCalendarWidget QToolButton:hover {{ background-color:{TURQ}; color:white; }}
            QCalendarWidget QSpinBox {{ background-color:{BG_INPUT}; color:{TEXT_PRIMARY};
                border:1px solid {BORDER}; border-radius:6px; padding:2px 6px; font-family:Georgia; }}
            QCalendarWidget QWidget#qt_calendar_navigationbar {{ background-color:{BG_INPUT};
                border-radius:10px; padding:6px; margin-bottom:4px; }}
            QCalendarWidget QTableView {{ background-color:{BG_CARD}; border:none; }}""")
        cal_row = QHBoxLayout(); cal_row.addStretch(); cal_row.addWidget(self._edit_cal); cal_row.addStretch()
        dp_lay.addLayout(cal_row); dp_lay.addStretch()
        self._edit_stack.addWidget(date_panel)

        # Panel 1 - Exercises & Notes tab
        exer_panel = QWidget(); exer_panel.setStyleSheet(f"background-color:{BG_MAIN};")
        ep_lay = QVBoxLayout(exer_panel); ep_lay.setContentsMargins(24,16,24,16); ep_lay.setSpacing(10)
        ep_lay.addWidget(make_label("🏋️  Exercises:", 14, bold=True, color=TEXT_MUTED))
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setStyleSheet("border:none;")
        inner = QWidget(); inner.setStyleSheet(f"background-color:{BG_MAIN};")
        self._inner = QVBoxLayout(inner); self._inner.setSpacing(10)

        # Pre-populate exercise cards with the workout's existing exercises
        for e in self.workout.exercises:
            card = ExerciseCard()
            card.set_data({"name":e.name,"muscle_group":e.muscle_group,"sets":str(e.sets),"reps":str(e.reps),"weight":str(e.weight)})
            card.remove_btn.clicked.connect(lambda _,c=card: self._rm(c))
            self.exercise_cards.append(card); self._inner.addWidget(card)

        # "Add Exercise" button at the bottom
        ab = QPushButton("＋ Add Exercise"); ab.setStyleSheet(outline_btn(TURQ))
        ab.setFixedHeight(38); ab.clicked.connect(self._add)
        self._inner.addWidget(ab)

        # Notes textarea pre-filled with existing notes
        self._inner.addWidget(make_label("📝  Notes:", 14, bold=True, color=TEXT_MUTED))
        self.notes_input = QTextEdit(self.workout.notes or "")
        self.notes_input.setStyleSheet(INPUT_STYLE); self.notes_input.setMaximumHeight(80)
        self._inner.addWidget(self.notes_input)
        scroll.setWidget(inner); ep_lay.addWidget(scroll)
        self._edit_stack.addWidget(exer_panel)

        # Save button bar at the bottom
        save_bar = QWidget(); save_bar.setFixedHeight(66)
        save_bar.setStyleSheet(f"background-color:{BG_CARD}; border-top:2px solid {BORDER};")
        sb_lay = QHBoxLayout(save_bar); sb_lay.setContentsMargins(24,10,24,10)
        sb = QPushButton("💾  Save Changes"); sb.setStyleSheet(grad_btn(TURQ,PURPLE))
        sb.setFixedHeight(46); sb.clicked.connect(self.accept)
        sb_lay.addWidget(sb)
        outer.addWidget(save_bar)

        # Wire tab buttons to switch panels, start on the Date tab
        self._tab_date_btn.clicked.connect(lambda: self._switch_tab(0))
        self._tab_exer_btn.clicked.connect(lambda: self._switch_tab(1))
        self._switch_tab(0)

    # Switch between Date tab and Exercises & Notes tab, updating button styles
    def _switch_tab(self, idx):
        self._edit_stack.setCurrentIndex(idx)
        for i, (btn, color) in enumerate([(self._tab_date_btn, TURQ), (self._tab_exer_btn, CORAL)]):
            if i == idx:
                btn.setStyleSheet(f"""QPushButton {{
                    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {color},stop:1 {color}CC);
                    color:white; border:none; border-bottom:3px solid white;
                    font-size:13px; font-weight:bold; font-family:Georgia; }}""")
            else:
                btn.setStyleSheet(f"""QPushButton {{
                    background:transparent; color:{TEXT_MUTED}; border:none;
                    font-size:13px; font-family:Georgia; }}
                    QPushButton:hover {{ background:{color}18; color:{color}; }}""")

    # Calendar callback - updates the stored edit date and refreshes the banner
    def _on_edit_date_picked(self, qdate):
        self._edit_date = qdate.toString("yyyy-MM-dd")
        self._refresh_edit_date_lbl()

    # Updates the date banner with the formatted date string
    def _refresh_edit_date_lbl(self):
        try:
            d = date.fromisoformat(self._edit_date)
            self._edit_date_lbl.setText(f"📅  {d.strftime('%A, %B %d %Y')}")
        except:
            self._edit_date_lbl.setText(f"📅  {self._edit_date}")

    # Add a new empty exercise card (inserted before the bottom buttons)
    def _add(self):
        card = ExerciseCard(); card.remove_btn.clicked.connect(lambda _,c=card: self._rm(c))
        self.exercise_cards.append(card); self._inner.insertWidget(self._inner.count()-3, card)

    # Remove an exercise card (but keep at least one card)
    def _rm(self, card):
        if len(self.exercise_cards) <= 1: return
        self.exercise_cards.remove(card); card.deleteLater()

    # Returns the edited workout data as a dict for the presenter to send to the server
    def get_data(self):
        return {
            "date": self._edit_date,
            "exercises": [c.get_data() for c in self.exercise_cards if c.is_valid()],
            "notes": self.notes_input.toPlainText().strip()
        }


# Modal showing AI-generated content (progress analysis or workout suggestions)
class AIResultDialog(QDialog):
    def __init__(self, title, content, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title); self.setMinimumSize(640,500)
        self.setStyleSheet(f"background-color:{BG_MAIN}; color:{TEXT_PRIMARY};")

        # Layout: title at top, scrollable content area, close button at bottom
        lay=QVBoxLayout(self); lay.setContentsMargins(28,28,28,28); lay.setSpacing(18)
        lay.addWidget(make_label(title,20,bold=True,color=TURQ,align=Qt.AlignmentFlag.AlignCenter))
        scroll=QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"border:none; background-color:{BG_CARD}; border-radius:12px;")
        lbl=make_label(content,13); lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignTop); lbl.setContentsMargins(16,16,16,16)
        scroll.setWidget(lbl); lay.addWidget(scroll)
        cb=QPushButton("Close"); cb.setStyleSheet(grad_btn(CORAL,PURPLE)); cb.setFixedHeight(46); cb.clicked.connect(self.close)
        lay.addWidget(cb)


# Home page - dashboard with stats cards, hero title, and the main "Log Workout" button
class HomePage(QWidget):
    def __init__(self, presenter):
        super().__init__()
        self.presenter = presenter
        self.setStyleSheet(f"background-color:{BG_MAIN};")
        self._build()

    # Keep the animated background and scroll area sized to the full window on resize
    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self,'_bg'): self._bg.setGeometry(0,0,self.width(),self.height())
        if hasattr(self,'_scroll'): self._scroll.setGeometry(0,0,self.width(),self.height())

    def _build(self):
        # Animated gradient blobs as a background layer (sits behind the scroll area)
        self._bg = GradientBackground(self); self._bg.setGeometry(0,0,1200,900); self._bg.lower()
        self._scroll = QScrollArea(self); self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet("border:none; background:transparent;")
        self._scroll.setGeometry(0,0,1200,900); self._scroll.setAutoFillBackground(False)
        vp=self._scroll.viewport(); vp.setAutoFillBackground(False); vp.setStyleSheet("background:transparent;")

        # Main content container with vertical layout
        c=QWidget(); c.setStyleSheet("background:transparent;")
        lay=QVBoxLayout(c); lay.setSpacing(28); lay.setContentsMargins(36,40,36,40)

        # Hero section: big title, subtitle, and decorative divider
        hero=QLabel("🏋️ GymApp"); hero.setFont(QFont("Georgia",48,QFont.Weight.Bold))
        hero.setStyleSheet(f"color:{TEXT_PRIMARY}; background:transparent; border:none;")
        hero.setAlignment(Qt.AlignmentFlag.AlignCenter); lay.addWidget(hero)

        sub=QLabel("Your AI-Powered Fitness Companion"); sub.setFont(QFont("Georgia",18))
        sub.setStyleSheet(f"color:{TURQ}; background:transparent; border:none; font-style:italic;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter); lay.addWidget(sub)

        div=QLabel("✦ ✦ ✦"); div.setFont(QFont("Arial",16))
        div.setStyleSheet(f"color:{YELLOW}; background:transparent; border:none;")
        div.setAlignment(Qt.AlignmentFlag.AlignCenter); lay.addWidget(div)

        # Four stat cards in a row - updated dynamically by update_stats()
        row=QHBoxLayout(); row.setSpacing(16)
        self.c_total  = GlowStatCard("Total Workouts","0","🏋️",CORAL)
        self.c_streak = GlowStatCard("Weekly Streak","0 weeks","🔥",TURQ)
        self.c_week   = GlowStatCard("This Week","0 workouts","🎯",YELLOW)
        self.c_muscle = GlowStatCard("Top Muscle","—","💪",PURPLE)
        for c2 in [self.c_total,self.c_streak,self.c_week,self.c_muscle]: row.addWidget(c2)
        lay.addLayout(row)

        # Section header inviting the user to log a workout
        lt=QLabel("➕  Ready to Train?"); lt.setFont(QFont("Georgia",22,QFont.Weight.Bold))
        lt.setStyleSheet(f"color:{CORAL}; background:transparent; border:none;"); lay.addWidget(lt)

        ls=QLabel("Tap the button below to log today's workout in 3 quick steps.")
        ls.setFont(QFont("Georgia",14))
        ls.setStyleSheet(f"color:{TEXT_MUTED}; background:transparent; border:none;"); lay.addWidget(ls)

        # The main call-to-action button - opens the WorkoutWizardDialog
        self.log_btn = QPushButton("🏋️   Log Your Workout")
        self.log_btn.setFixedHeight(72); self.log_btn.setFont(QFont("Georgia",20,QFont.Weight.Bold))
        self.log_btn.setStyleSheet(f"""QPushButton {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {CORAL},stop:0.5 {PURPLE},stop:1 {TURQ});
            color:white; border:none; border-radius:20px; font-size:20px; font-weight:bold; font-family:Georgia; }}
            QPushButton:hover {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {TURQ},stop:0.5 {PURPLE},stop:1 {CORAL}); }}""")
        self.log_btn.clicked.connect(self._open_wizard); lay.addWidget(self.log_btn)

        # About section with app description
        bt=QLabel("— About GymApp —"); bt.setFont(QFont("Georgia",16,QFont.Weight.Bold))
        bt.setStyleSheet(f"color:{PURPLE}; background:transparent; border:none;")
        bt.setAlignment(Qt.AlignmentFlag.AlignCenter); lay.addWidget(bt)

        bio=(
            "GymApp combines smart workout tracking with the power of AI to give you a complete "
            "fitness experience. Log every exercise by muscle group — chest, back, shoulders, "
            "biceps, triceps, or legs — and track your sets, reps, and weights with ease.\n\n"
            "On the Workouts page, review every workout you've logged, edit or delete past sessions, "
            "and watch your progress update with a visual breakdown of your muscle group volume. "
            "Powered by Claude AI, GymApp generates fully personalized workouts and delivers honest "
            "insights about your performance trends and consistency.\n\n"
            "And when you need guidance beyond the numbers, chat with your personal AI Coach — "
            "ask anything about nutrition, recovery, or training strategy — and save your favorite "
            "conversations to revisit anytime. GymApp is your training partner, analyst, and coach."
        )
        bl=QLabel(bio); bl.setFont(QFont("Georgia",15))
        bl.setStyleSheet(f"color:{TEXT_PRIMARY}; background:transparent; border:none;")
        bl.setWordWrap(True); bl.setAlignment(Qt.AlignmentFlag.AlignJustify); lay.addWidget(bl)

        # Footer
        fl=QLabel("Made with 💪 and ❤️  — GymApp © 2026"); fl.setFont(QFont("Georgia",12))
        fl.setStyleSheet(f"color:{TEXT_MUTED}; background:transparent; border:none;")
        fl.setAlignment(Qt.AlignmentFlag.AlignCenter); lay.addWidget(fl)
        lay.addStretch()

        # Final assembly: scroll area inside the page, background stays behind
        self._scroll.setWidget(c)
        outer=QVBoxLayout(self); outer.setContentsMargins(0,0,0,0); outer.addWidget(self._scroll)
        self._bg.raise_(); self._scroll.raise_()

    # Opens the workout wizard - if user accepts, sends the data to the presenter to save
    def _open_wizard(self):
        wizard = WorkoutWizardDialog(self)
        if wizard.exec():
            self.presenter.save_workout(
                exercises=wizard.get_exercises(),
                notes=wizard.get_notes(),
                workout_date=wizard.get_date()
            )

    # Update all four stat cards based on the user's workout history
    def update_stats(self, workouts):
        self.c_total.update_value(str(len(workouts)))

        # "This week" = workouts since Monday of this week
        today=date.today(); ws=today.toordinal()-today.weekday()
        tw=sum(1 for w in workouts if date.fromisoformat(w.date).toordinal()>=ws)
        self.c_week.update_value(f"{tw} workouts")

        # Streak and top muscle group
        self.c_streak.update_value(f"{self._streak(workouts)} weeks")
        if workouts:
            am=[e.muscle_group for w in workouts for e in w.exercises]
            if am: self.c_muscle.update_value(Counter(am).most_common(1)[0][0])

    # Calculate consecutive weeks with at least one workout (current streak)
    def _streak(self, workouts):
        if not workouts: return 0
        weeks=set()
        for w in workouts:
            d=date.fromisoformat(w.date); yr,wk,_=d.isocalendar(); weeks.add((yr,wk))
        today=date.today(); s=0; yr,wk,_=today.isocalendar()
        while (yr,wk) in weeks:
            s+=1; p=date.fromordinal(date.fromisocalendar(yr,wk,1).toordinal()-7); yr,wk,_=p.isocalendar()
        return s


# History page - shows all logged workouts in a table with search, AI buttons, and a chart
class HistoryPage(QWidget):
    def __init__(self, presenter):
        super().__init__()
        self.presenter = presenter; self.workouts = []
        self.setStyleSheet(f"background-color:{BG_MAIN};"); self._build()

    def _build(self):
        lay=QVBoxLayout(self); lay.setContentsMargins(28,28,28,28); lay.setSpacing(18)
        lay.addWidget(make_label("💪  Workouts", 24, bold=True, color=TEXT_PRIMARY))

        # Search bar - filters the table by date, exercise name, or muscle group
        search_row = QHBoxLayout(); search_row.setSpacing(10)
        search_icon = make_label("🔍", 16)
        search_icon.setFixedWidth(28)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by date, exercise or muscle group...")
        self.search_input.setFixedHeight(44)
        self.search_input.setStyleSheet(f"""QLineEdit {{
            background:{BG_CARD}; border:2px solid {BORDER}; border-radius:12px;
            padding:0 14px; font-size:14px; font-family:Georgia; color:{TEXT_PRIMARY}; }}
            QLineEdit:focus {{ border:2px solid {TURQ}; }}""")
        self.search_input.textChanged.connect(self._filter_workouts)
        clear_btn = QPushButton("✕")
        clear_btn.setFixedSize(44, 44)
        clear_btn.setStyleSheet(f"""QPushButton {{ background:{BG_INPUT}; border:2px solid {BORDER};
            border-radius:12px; color:{TEXT_MUTED}; font-size:14px; }}
            QPushButton:hover {{ background:{CORAL}22; color:{CORAL}; }}""")
        clear_btn.clicked.connect(lambda: self.search_input.clear())
        search_row.addWidget(search_icon); search_row.addWidget(self.search_input); search_row.addWidget(clear_btn)
        lay.addLayout(search_row)

        # Two big AI action buttons - generate today's workout / analyze progress
        ai=QHBoxLayout(); ai.setSpacing(18)
        gb=QPushButton("🤖   Generate Today's Workout"); gb.setStyleSheet(grad_btn(CORAL,PURPLE))
        gb.setFixedHeight(64); gb.setFont(QFont("Georgia",15,QFont.Weight.Bold))
        gb.clicked.connect(lambda: self.presenter.generate_today_workout())
        ab=QPushButton("📈   Analyze My Progress"); ab.setStyleSheet(grad_btn(TURQ,YELLOW,TEXT_PRIMARY))
        ab.setFixedHeight(64); ab.setFont(QFont("Georgia",15,QFont.Weight.Bold))
        ab.clicked.connect(lambda: self.presenter.analyze_progress())
        ai.addWidget(gb); ai.addWidget(ab); lay.addLayout(ai)

        # Bar chart showing volume per muscle group, wrapped in a styled card
        cf=QFrame(); cf.setStyleSheet(f"QFrame {{ background-color:{BG_CARD}; border:2px solid {BORDER}; border-radius:18px; }}")
        cl=QVBoxLayout(cf); cl.setContentsMargins(12,10,12,10); cl.setSpacing(4)
        cl.addWidget(make_label("📊  Muscle Group Volume", 13, bold=True, color=CORAL))
        self.chart=MuscleBarChart(); cl.addWidget(self.chart); lay.addWidget(cf)

        # Table showing all workouts with edit/delete actions per row
        self.table=QTableWidget(); self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Date","Exercises","Notes","Actions"])
        self.table.setStyleSheet(f"""
            QTableWidget {{ background-color:{BG_CARD}; border:2px solid {BORDER}; border-radius:14px;
                gridline-color:{BORDER}; color:{TEXT_PRIMARY}; font-family:Georgia; }}
            QHeaderView::section {{ background-color:{BG_INPUT}; color:{TURQ}; padding:12px;
                font-weight:bold; font-family:Georgia; border:none; border-bottom:2px solid {BORDER}; font-size:13px; }}
            QTableWidget::item {{ padding:10px; font-family:Georgia; }}
            QTableWidget::item:selected {{ background-color:{BG_INPUT}; color:{TEXT_PRIMARY}; }}""")
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)

        # Configure column resize behavior - Date and Actions auto-size, others stretch
        hh=self.table.horizontalHeader()
        hh.setSectionResizeMode(0, hh.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, hh.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, hh.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, hh.ResizeMode.ResizeToContents)
        lay.addWidget(self.table)

    # Called by the presenter to populate the page with the user's workouts
    def display_workouts(self, workouts):
        self.workouts = workouts
        self._render_table(workouts)

    # Render the table rows from a list of workouts (also updates the chart)
    def _render_table(self, workouts):
        self.table.setRowCount(len(workouts))
        for row,wo in enumerate(workouts):
            # Build a multi-line exercises summary for the cell
            ex="\n".join([f"• {MUSCLE_META.get(e.muscle_group,{}).get('emoji','•')} {e.name} ({e.muscle_group}): {e.sets}×{e.reps} @ {e.weight}kg" for e in wo.exercises])
            self.table.setItem(row,0,QTableWidgetItem(wo.date))
            self.table.setItem(row,1,QTableWidgetItem(ex))

            # Notes column shows a sentiment emoji prefix from the AI
            notes_text = wo.notes or ""
            sentiment_emoji = self._get_sentiment(notes_text)
            display_notes = f"{sentiment_emoji} {notes_text}" if notes_text else ""
            self.table.setItem(row,2,QTableWidgetItem(display_notes))

            # Action buttons (edit + delete) embedded in the last column
            aw=QWidget(); aw.setStyleSheet(f"background-color:{BG_CARD};")
            al=QHBoxLayout(aw); al.setContentsMargins(4,4,4,4); al.setSpacing(2)
            eb=QPushButton("✏️"); eb.setFixedSize(40,40); eb.setFont(QFont("Arial",20))
            eb.setStyleSheet(f"QPushButton {{ background:transparent; border:none; font-size:20px; }} QPushButton:hover {{ background:{TURQ}22; border-radius:8px; }}")
            eb.clicked.connect(lambda _,w=wo: self._edit(w))
            db=QPushButton("🗑️"); db.setFixedSize(40,40); db.setFont(QFont("Arial",20))
            db.setStyleSheet(f"QPushButton {{ background:transparent; border:none; font-size:20px; }} QPushButton:hover {{ background:{CORAL}22; border-radius:8px; }}")
            db.clicked.connect(lambda _,wid=wo.id: self._delete(wid))
            al.addWidget(eb); al.addWidget(db)
            self.table.setCellWidget(row,3,aw); self.table.resizeRowToContents(row)

        # Update the bar chart with the muscle group counts
        self.chart.set_data(Counter([e.muscle_group for w in self.workouts for e in w.exercises]))

    # Filter workouts based on search query - matches against date, exercises, or notes
    def _filter_workouts(self, query):
        query = query.lower().strip()
        if not query:
            self._render_table(self.workouts)
            return
        filtered = []
        for wo in self.workouts:
            date_match = query in wo.date.lower()
            notes_match = query in (wo.notes or "").lower()
            ex_match = any(query in e.name.lower() or query in e.muscle_group.lower()
                          for e in wo.exercises)
            if date_match or notes_match or ex_match:
                filtered.append(wo)
        self._render_table(filtered)

    # Calls the AI sentiment endpoint to get an emoji for the workout notes
    def _get_sentiment(self, text):
        if not text.strip():
            return ""
        try:
            resp = requests.post(f"{SERVER_URL}/ai/sentiment",
                                 json={"text": text}, timeout=5)
            if resp.status_code == 200:
                return resp.json().get("emoji", "")
        except Exception:
            pass
        return ""

    # Open the edit dialog and forward the changes to the presenter
    def _edit(self, workout):
        d=EditWorkoutDialog(workout,self)
        if d.exec():
            data=d.get_data()
            exs=[Exercise(name=e["name"],muscle_group=e["muscle_group"],sets=int(e["sets"]),reps=int(e["reps"]),weight=float(e["weight"])) for e in data["exercises"]]
            self.presenter.update_workout(Workout(id=workout.id,date=data["date"],exercises=exs,notes=data["notes"]))

    # Confirm deletion via dialog before forwarding to the presenter
    def _delete(self, wid):
        if confirm_dialog(self,"Delete Workout","Are you sure you want to\ndelete this workout?"):
            self.presenter.delete_workout(wid)


# Chat page - main chat panel on the left, saved chats list on the right
class ChatPage(QWidget):
    def __init__(self, presenter):
        super().__init__()
        self.presenter=presenter
        self.setStyleSheet(f"background-color:{BG_MAIN};"); self._build()

    def _build(self):
        lay=QHBoxLayout(self); lay.setContentsMargins(28,28,28,28); lay.setSpacing(18)

        # Main chat container (3/4 of the width) with header, message area, and input bar
        cf=QFrame(); cf.setStyleSheet(f"QFrame {{ background-color:{BG_CARD}; border:2px solid {BORDER}; border-radius:20px; }}")
        cl=QVBoxLayout(cf); cl.setContentsMargins(18,18,18,18); cl.setSpacing(12)

        # Header row: AI Coach title with New Chat and Save buttons
        hr=QHBoxLayout(); hr.addWidget(make_label("🏋️  AI Coach",20,bold=True,color=TURQ)); hr.addStretch()
        nb=QPushButton("✚ New Chat"); nb.setStyleSheet(grad_btn(TURQ,PURPLE)); nb.setFixedHeight(38); nb.clicked.connect(lambda: self.presenter.new_chat())
        sb=QPushButton("💾 Save"); sb.setStyleSheet(outline_btn(YELLOW)); sb.setFixedHeight(38); sb.clicked.connect(self._save)
        hr.addWidget(nb); hr.addWidget(sb); cl.addLayout(hr)

        # Scrollable area where chat message bubbles get added dynamically
        self.chat_scroll=QScrollArea(); self.chat_scroll.setWidgetResizable(True); self.chat_scroll.setStyleSheet("border:none;")
        self.chat_container=QWidget(); self.chat_container.setStyleSheet(f"background-color:{BG_MAIN};")
        self.msgs_lay=QVBoxLayout(self.chat_container); self.msgs_lay.setSpacing(12)
        self.msgs_lay.setAlignment(Qt.AlignmentFlag.AlignTop); self.msgs_lay.addStretch()
        self.chat_scroll.setWidget(self.chat_container); cl.addWidget(self.chat_scroll)
        self._welcome()

        # Input bar at the bottom: text field + Send button
        ir=QHBoxLayout()
        self.chat_input=QLineEdit(); self.chat_input.setPlaceholderText("Ask your AI coach anything...")
        self.chat_input.setStyleSheet(INPUT_STYLE); self.chat_input.setFixedHeight(46); self.chat_input.returnPressed.connect(self._send)
        send=QPushButton("Send ➤"); send.setStyleSheet(grad_btn(TURQ,PURPLE)); send.setFixedHeight(46); send.setFixedWidth(115); send.clicked.connect(self._send)
        ir.addWidget(self.chat_input); ir.addWidget(send); cl.addLayout(ir)
        lay.addWidget(cf,3)

        # Right sidebar (1/4 of width): list of saved chats
        sf=QFrame(); sf.setStyleSheet(f"QFrame {{ background-color:{BG_CARD}; border:2px solid {BORDER}; border-radius:20px; }}")
        sf.setFixedWidth(250)
        sl=QVBoxLayout(sf); sl.setContentsMargins(16,16,16,16); sl.setSpacing(12)
        sl.addWidget(make_label("💾  Saved Chats",15,bold=True,color=PURPLE))
        self.saved_scroll=QScrollArea(); self.saved_scroll.setWidgetResizable(True); self.saved_scroll.setStyleSheet("border:none;")
        self.saved_container=QWidget(); self.saved_container.setStyleSheet(f"background-color:{BG_CARD};")
        self.saved_lay=QVBoxLayout(self.saved_container); self.saved_lay.setSpacing(8); self.saved_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.saved_scroll.setWidget(self.saved_container); sl.addWidget(self.saved_scroll)
        lay.addWidget(sf,1)

    # Welcome message shown at the start of every new chat
    def _welcome(self):
        w=QFrame(); w.setStyleSheet(f"QFrame {{ background-color:{BG_INPUT}; border:2px solid {TURQ}55; border-radius:14px; }}")
        wl=QVBoxLayout(w); wl.setContentsMargins(18,14,18,14)
        wl.addWidget(make_label("👋 Welcome to your AI Coach!",15,bold=True,color=TURQ))
        wl.addWidget(make_label("Ask me anything about workouts, nutrition, recovery, or get a personalized training plan.",13,color=TEXT_MUTED))
        self.msgs_lay.insertWidget(self.msgs_lay.count()-1,w)

    # Triggered when user submits a message - clears input and forwards to presenter
    def _send(self):
        t=self.chat_input.text().strip()
        if not t: return
        self.chat_input.clear(); self.presenter.send_chat_message(t)

    # Triggered by the Save button - asks for a title then forwards to presenter
    def _save(self):
        title,ok=input_dialog(self,"Save Chat","Enter a title for this chat:")
        if ok and title: self.presenter.save_current_chat(title)

    # Display a chat bubble - turquoise on the right for user, purple on the left for AI
    def display_message(self, sender, text, is_user):
        bub=QFrame()
        bub.setStyleSheet(f"QFrame {{ background-color:{'#E8F8F6' if is_user else '#F8F0FF'}; border:2px solid {TURQ if is_user else PURPLE}; border-radius:14px; }}")
        bl=QVBoxLayout(bub); bl.setContentsMargins(16,12,16,12)
        bl.addWidget(make_label(sender,11,bold=True,color=TURQ if is_user else PURPLE))
        ml=make_label(text,13); ml.setWordWrap(True); bl.addWidget(ml)
        row=QHBoxLayout()
        if is_user: row.addStretch(); row.addWidget(bub)
        else: row.addWidget(bub); row.addStretch()
        self.msgs_lay.insertLayout(self.msgs_lay.count()-1,row)
        # Auto-scroll to the bottom so the latest message is visible
        self.chat_scroll.verticalScrollBar().setValue(self.chat_scroll.verticalScrollBar().maximum())

    # Clear all chat messages and show the welcome message again
    def clear_chat(self):
        while self.msgs_lay.count()>1:
            item=self.msgs_lay.takeAt(0)
            if item.widget(): item.widget().deleteLater()
            elif item.layout(): self._clr(item.layout())
        self._welcome()

    # Helper: recursively clear a layout's contents
    def _clr(self, layout):
        while layout.count():
            item=layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()

    # Render the saved chats list in the right sidebar - each row has a load button and a delete button
    def load_saved_chats(self, chats):
        while self.saved_lay.count():
            item=self.saved_lay.takeAt(0)
            if item.widget(): item.widget().deleteLater()
            elif item.layout(): self._clr(item.layout())
        if not chats:
            self.saved_lay.addWidget(make_label("No saved chats yet",11,color=TEXT_MUTED)); return
        for chat in chats:
            rw=QWidget(); rw.setStyleSheet(f"background-color:{BG_CARD};")
            rl=QHBoxLayout(rw); rl.setContentsMargins(0,0,0,0); rl.setSpacing(6)
            lb=QPushButton(f"💬 {chat['title'][:14]}"); lb.setStyleSheet(outline_btn(PURPLE))
            lb.setFixedHeight(36); lb.setToolTip(f"{chat['title']}\n{chat['created_at']}")
            lb.clicked.connect(lambda _,m=chat["messages"]: self.presenter.load_chat(m))
            db=QPushButton("🗑️"); db.setFixedSize(40,36); db.setFont(QFont("Arial",18))
            db.setStyleSheet(f"QPushButton {{ background:transparent; border:none; font-size:18px; }} QPushButton:hover {{ background:{CORAL}22; border-radius:8px; }}")
            db.clicked.connect(lambda _,cid=chat["id"]: self._del_chat(cid))
            rl.addWidget(lb,1); rl.addWidget(db); self.saved_lay.addWidget(rw)

    # Confirm deletion before forwarding to presenter
    def _del_chat(self, cid):
        if confirm_dialog(self,"Delete Chat","Are you sure you want to\ndelete this chat?","💬"):
            self.presenter.delete_chat(cid)


# Login window - first thing the user sees, supports both login and registration
class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GymApp — Login")
        self.setFixedSize(480, 580)
        self.setStyleSheet(f"background-color:{BG_MAIN};")
        self._mode = "login"
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(50, 40, 50, 40)
        lay.setSpacing(0)

        # Logo and app title at the top
        logo = QLabel("🏋️"); logo.setFont(QFont("Arial", 52))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("background:transparent; border:none;")
        lay.addWidget(logo)

        title = make_label("GymApp", 32, bold=True, color=TEXT_PRIMARY,
                           align=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(title)

        sub = make_label("Your AI-Powered Fitness Companion", 13, color=TEXT_MUTED,
                         align=Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet(f"color:{TEXT_MUTED}; background:transparent; font-style:italic;")
        lay.addWidget(sub)
        lay.addSpacing(32)

        # Card containing the form
        card = QFrame()
        card.setStyleSheet(f"""QFrame {{
            background-color:{BG_CARD}; border:2px solid {BORDER};
            border-radius:20px; }}""")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(32, 28, 32, 28)
        card_lay.setSpacing(16)

        # Login / Register tab buttons - switch between modes
        tab_row = QHBoxLayout(); tab_row.setSpacing(0)
        self._login_tab = QPushButton("Login")
        self._register_tab = QPushButton("Register")
        for btn in [self._login_tab, self._register_tab]:
            btn.setFixedHeight(40)
            btn.setFont(QFont("Georgia", 13, QFont.Weight.Bold))
            btn.setStyleSheet(f"""QPushButton {{
                background:transparent; color:{TEXT_MUTED}; border:none;
                border-bottom:3px solid transparent; font-family:Georgia; }}""")
        self._login_tab.clicked.connect(lambda: self._switch("login"))
        self._register_tab.clicked.connect(lambda: self._switch("register"))
        tab_row.addWidget(self._login_tab)
        tab_row.addWidget(self._register_tab)
        card_lay.addLayout(tab_row)

        # Username input field
        card_lay.addWidget(make_label("Username", 12, color=TEXT_MUTED))
        self._username = QLineEdit()
        self._username.setPlaceholderText("Enter your username")
        self._username.setFixedHeight(46)
        self._username.setStyleSheet(f"""QLineEdit {{
            background:{BG_INPUT}; border:2px solid {BORDER}; border-radius:12px;
            padding:0 14px; font-size:14px; font-family:Georgia; color:{TEXT_PRIMARY}; }}
            QLineEdit:focus {{ border:2px solid {TURQ}; }}""")
        card_lay.addWidget(self._username)

        # Password input field with masked text
        card_lay.addWidget(make_label("Password", 12, color=TEXT_MUTED))
        self._password = QLineEdit()
        self._password.setPlaceholderText("Enter your password")
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.setFixedHeight(46)
        self._password.setStyleSheet(f"""QLineEdit {{
            background:{BG_INPUT}; border:2px solid {BORDER}; border-radius:12px;
            padding:0 14px; font-size:14px; font-family:Georgia; color:{TEXT_PRIMARY}; }}
            QLineEdit:focus {{ border:2px solid {TURQ}; }}""")
        card_lay.addWidget(self._password)

        # Confirm password field - shown only in register mode
        self._confirm_lbl = make_label("Confirm Password", 12, color=TEXT_MUTED)
        self._confirm = QLineEdit()
        self._confirm.setPlaceholderText("Repeat your password")
        self._confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self._confirm.setFixedHeight(46)
        self._confirm.setStyleSheet(f"""QLineEdit {{
            background:{BG_INPUT}; border:2px solid {BORDER}; border-radius:12px;
            padding:0 14px; font-size:14px; font-family:Georgia; color:{TEXT_PRIMARY}; }}
            QLineEdit:focus {{ border:2px solid {PURPLE}; }}""")
        card_lay.addWidget(self._confirm_lbl)
        card_lay.addWidget(self._confirm)

        # Error message label (shown when login/register fails)
        self._error_lbl = QLabel("")
        self._error_lbl.setFont(QFont("Georgia", 12))
        self._error_lbl.setStyleSheet(f"color:{CORAL}; background:transparent; border:none;")
        self._error_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._error_lbl.setWordWrap(True)
        card_lay.addWidget(self._error_lbl)

        # Submit button - text changes between "Login" and "Create Account" depending on mode
        self._submit_btn = QPushButton("Login")
        self._submit_btn.setFixedHeight(50)
        self._submit_btn.setFont(QFont("Georgia", 15, QFont.Weight.Bold))
        self._submit_btn.setStyleSheet(f"""QPushButton {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {TURQ},stop:1 {PURPLE});
            color:white; border:none; border-radius:14px;
            font-size:15px; font-weight:bold; font-family:Georgia; }}
            QPushButton:hover {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {PURPLE},stop:1 {TURQ}); }}""")
        self._submit_btn.clicked.connect(self._submit)
        # Pressing Enter in either password field also submits
        self._password.returnPressed.connect(self._submit)
        self._confirm.returnPressed.connect(self._submit)
        card_lay.addWidget(self._submit_btn)

        lay.addWidget(card)
        lay.addStretch()
        # Start in login mode by default
        self._switch("login")

    # Switch between login and register modes - shows/hides confirm field and updates tab styles
    def _switch(self, mode):
        self._mode = mode
        is_register = mode == "register"
        self._confirm_lbl.setVisible(is_register)
        self._confirm.setVisible(is_register)
        self._submit_btn.setText("Create Account" if is_register else "Login")
        self._error_lbl.setText("")

        # Update tab button styling - active tab has colored bottom border
        colors = [TURQ, PURPLE]
        tabs = [self._login_tab, self._register_tab]
        modes = ["login", "register"]
        for i, (btn, col, m) in enumerate(zip(tabs, colors, modes)):
            if m == mode:
                btn.setStyleSheet(f"""QPushButton {{
                    background:transparent; color:{col};
                    border:none; border-bottom:3px solid {col};
                    font-size:13px; font-weight:bold; font-family:Georgia; }}""")
            else:
                btn.setStyleSheet(f"""QPushButton {{
                    background:transparent; color:{TEXT_MUTED};
                    border:none; border-bottom:3px solid transparent;
                    font-size:13px; font-family:Georgia; }}""")

    # Submit handler - validates input and sends login/register request to the server
    def _submit(self):
        username = self._username.text().strip()
        password = self._password.text()
        self._error_lbl.setText("")

        # Basic validation - both fields are required
        if not username or not password:
            self._error_lbl.setText("Please fill in all fields.")
            return

        try:
            if self._mode == "register":
                # Registration: also verify that the confirm field matches
                confirm = self._confirm.text()
                if password != confirm:
                    self._error_lbl.setText("Passwords do not match.")
                    return
                resp = requests.post(f"{SERVER_URL}/auth/register",
                                     json={"username": username, "password": password}, timeout=10)
                if resp.status_code == 201:
                    data = resp.json()
                    self._on_success(data["id"], data["username"])
                else:
                    self._error_lbl.setText(resp.json().get("detail", "Registration failed."))
            else:
                # Login flow
                resp = requests.post(f"{SERVER_URL}/auth/login",
                                     json={"username": username, "password": password}, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    self._on_success(data["id"], data["username"])
                else:
                    self._error_lbl.setText("Invalid username or password.")
        except requests.exceptions.ConnectionError:
            self._error_lbl.setText("Cannot connect to server. Is it running?")
        except Exception as e:
            self._error_lbl.setText(f"Error: {str(e)}")

    # On successful auth - build the main window, wire up the presenter, and hide the login window
    def _on_success(self, user_id, username):
        from presenter import WorkoutPresenter
        self.main_window = MainWindow(user_id=user_id, username=username)
        presenter = WorkoutPresenter(self.main_window, user_id=user_id)
        self.main_window.presenter = presenter
        # Pages must be initialized AFTER the presenter exists, then the data is loaded
        self.main_window.init_pages()
        presenter.refresh_all()
        self.main_window.show()
        # Use hide() instead of close() so the app process stays alive
        self.hide()


# Main app window with stacked pages (Home / Workouts / Chat) and bottom navigation
class MainWindow(QMainWindow):
    def __init__(self, user_id=1, username="User"):
        super().__init__()
        self.user_id = user_id
        self.username = username
        self.presenter=None
        self.setWindowTitle(f"🏋️ GymApp — {username}"); self.setMinimumSize(1060,800)
        self.setStyleSheet(f"background-color:{BG_MAIN};"); self._build()

    def _build(self):
        c=QWidget(); self.setCentralWidget(c)
        ml=QVBoxLayout(c); ml.setContentsMargins(0,0,0,0); ml.setSpacing(0)

        # Stack holds the three main pages - only one visible at a time
        self.stack=QStackedWidget(); self.stack.setStyleSheet(f"background-color:{BG_MAIN};")
        ml.addWidget(self.stack,1)

        # Bottom navigation bar
        nav=QWidget(); nav.setFixedHeight(72)
        nav.setStyleSheet(f"QWidget {{ background-color:{BG_CARD}; border-top:2px solid {BORDER}; }}")
        nl=QHBoxLayout(nav); nl.setContentsMargins(0,0,0,0); nl.setSpacing(0)
        ml.addWidget(nav)

        # Three nav buttons - Home, Workouts, AI Coach
        self.nav_buttons=[]
        for i,(emoji,label,color) in enumerate([("🏠","Home",TURQ),("📋","Workouts",CORAL),("🏋️","AI Coach",PURPLE)]):
            btn=QPushButton(f"{emoji}\n{label}"); btn.setFixedHeight(72); btn.setFont(QFont("Georgia",12))
            btn.setStyleSheet(self._nav_style(False,color))
            btn.clicked.connect(lambda _,idx=i: self._switch(idx))
            nl.addWidget(btn); self.nav_buttons.append((btn,color))

        # Logout button on the right side of the nav bar
        logout_btn=QPushButton(f"🚪\nLogout"); logout_btn.setFixedHeight(72); logout_btn.setFixedWidth(90)
        logout_btn.setFont(QFont("Georgia",11))
        logout_btn.setStyleSheet(f"""QPushButton {{
            background-color:transparent; color:{TEXT_MUTED}; border:none;
            font-size:11px; font-family:Georgia; }}
            QPushButton:hover {{ background-color:{CORAL}18; color:{CORAL}; }}""")
        logout_btn.clicked.connect(self._logout)
        nl.addWidget(logout_btn)

        # Pages are created later in init_pages() once the presenter is wired up
        self.home_page=self.history_page=self.chat_page=None

    # Build the three pages and load saved chats - called after the presenter is set
    def init_pages(self):
        self.home_page=HomePage(self.presenter)
        self.history_page=HistoryPage(self.presenter)
        self.chat_page=ChatPage(self.presenter)
        for p in [self.home_page,self.history_page,self.chat_page]: self.stack.addWidget(p)
        self._switch(0)
        self.chat_page.load_saved_chats(self.presenter.get_saved_chats())

    # Switch the visible page and update nav button highlights
    def _switch(self, idx):
        self.stack.setCurrentIndex(idx)
        for i,(btn,color) in enumerate(self.nav_buttons): btn.setStyleSheet(self._nav_style(i==idx,color))

    # Returns the CSS for a nav button - active state uses a colored top border
    def _nav_style(self, active, color):
        if active:
            return f"""QPushButton {{ background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {color}33,stop:1 {color}11);
                color:{color}; border:none; border-top:3px solid {color};
                font-size:13px; font-weight:bold; font-family:Georgia; }}"""
        return f"""QPushButton {{ background-color:transparent; color:{TEXT_MUTED}; border:none;
                font-size:13px; font-family:Georgia; }}
                QPushButton:hover {{ background-color:{color}18; color:{color}; }}"""

    # Logout handler - hide the main window and re-open the login window
    def _logout(self):
        from view import LoginWindow
        self._login_window = LoginWindow()
        self._login_window.show()
        self.hide()

    # Methods called by the presenter to update the UI (forward to the right page)
    def display_workouts(self, workouts):
        if self.history_page: self.history_page.display_workouts(workouts)
    def display_dashboard(self, workouts):
        if self.home_page: self.home_page.update_stats(workouts)
    def show_error(self, msg): info_dialog(self,"Error",msg,color=CORAL,emoji="❌")
    def show_success(self, msg):
        info_dialog(self,"Success",msg,color=GREEN,emoji="✅")
    def show_ai_result(self, title, content):
        if content: AIResultDialog(title,content,self).exec()
    def display_chat_message(self, sender, text, is_user):
        if self.chat_page: self.chat_page.display_message(sender,text,is_user)
    def clear_chat(self):
        if self.chat_page: self.chat_page.clear_chat()
    def load_saved_chats(self, chats):
        if self.chat_page: self.chat_page.load_saved_chats(chats)