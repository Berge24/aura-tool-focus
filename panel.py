"""
Pannello UI del Focus Timer.

Layout:
- Input "su cosa vuoi concentrarti?"
- Cerchio di progresso (custom QWidget con QPainter) + label centrale "25:00"
- 4 bottoni durata preset (25/5/15/custom)
- 3 bottoni controllo (Avvia / Pausa / Stop)
- Riepilogo del giorno
- Lista ultime sessioni

API pubblica: build_focus_panel(window).
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import (
    QColor, QFont, QPainter, QPen,
)
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

try:
    from tools.focus import (
        save_session, today_summary, recent_sessions,
        format_session_line, format_duration,
    )
except Exception:
    from focus import (
        save_session, today_summary, recent_sessions,
        format_session_line, format_duration,
    )


# ============================================================
# Custom widget: cerchio di progresso animato
# ============================================================

class ProgressRing(QWidget):
    """Cerchio di progresso ad anello con tempo centrale.

    Stato visivo:
      - progress in [0.0, 1.0]: 0 = appena partito, 1 = finito
      - center_text: testo grosso al centro (es. "25:00")
      - subtitle:   testo piccolo sotto (es. "in pausa" / "focus" / "fatto!")
      - color_idle / color_running / color_done: cambia in base allo stato
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.progress = 0.0
        self.center_text = "25:00"
        self.subtitle = "pronto"
        self._state = "idle"  # idle | running | paused | done

    def sizeHint(self) -> QSize:
        return QSize(300, 300)

    def set_state(self, state: str) -> None:
        self._state = state
        self.update()

    def set_progress(self, p: float) -> None:
        self.progress = max(0.0, min(1.0, p))
        self.update()

    def set_center_text(self, text: str) -> None:
        self.center_text = text
        self.update()

    def set_subtitle(self, text: str) -> None:
        self.subtitle = text
        self.update()

    def _color_for_state(self) -> QColor:
        if self._state == "running":
            return QColor("#22d3ee")  # cyan
        if self._state == "paused":
            return QColor("#facc15")  # yellow
        if self._state == "done":
            return QColor("#34d399")  # green
        return QColor("#a78bfa")      # purple (idle)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        side = min(self.width(), self.height())
        margin = 12
        rect_size = side - 2 * margin
        x = (self.width() - rect_size) // 2
        y = (self.height() - rect_size) // 2

        # Anello di sfondo (track)
        track_pen = QPen(QColor("#1e293b"), 14, Qt.SolidLine, Qt.RoundCap)
        p.setPen(track_pen)
        p.drawArc(x, y, rect_size, rect_size, 0, 360 * 16)

        # Arco di progresso (fill)
        fill_color = self._color_for_state()
        fill_pen = QPen(fill_color, 14, Qt.SolidLine, Qt.RoundCap)
        p.setPen(fill_pen)
        # Qt: 1 unit = 1/16 di grado, start angle 0 = ore 3, positivo = antiorario
        # Vogliamo partire dall'alto (90°) e ruotare in senso orario (negativo)
        start = 90 * 16
        span = -int(self.progress * 360 * 16)
        p.drawArc(x, y, rect_size, rect_size, start, span)

        # Testo centrale (tempo)
        p.setPen(QColor("#f1f5f9"))
        time_font = QFont("Arial", 42, QFont.Bold)
        p.setFont(time_font)
        p.drawText(
            self.rect().adjusted(0, -16, 0, -16),
            Qt.AlignCenter,
            self.center_text,
        )

        # Sottotitolo (stato)
        p.setPen(QColor("#94a3b8"))
        sub_font = QFont("Arial", 12)
        p.setFont(sub_font)
        p.drawText(
            self.rect().adjusted(0, 50, 0, 50),
            Qt.AlignCenter,
            self.subtitle,
        )


# ============================================================
# Pannello principale
# ============================================================

def build_focus_panel(window):
    card = window.open_tool_card(
        "Focus Timer",
        "Sessione Pomodoro con memoria delle attività",
        "🎯",
        "focus",
    )

    # ---------- Stato del timer (chiusura nelle callback) ----------
    state = {
        "duration_s": 25 * 60,      # durata totale impostata (sec)
        "remaining_s": 25 * 60,      # tempo rimasto (sec)
        "running": False,
        "started_at": None,          # datetime o None
        "task": "",
    }

    # ---------- Layout principale ----------
    box = QFrame()
    box.setStyleSheet(
        "QFrame { background: #0f172a; border-radius: 16px; padding: 12px; }"
    )
    layout = QVBoxLayout(box)
    layout.setSpacing(12)

    # Input "su cosa vuoi concentrarti"
    intro = QLabel("Su cosa vuoi concentrarti?")
    intro.setStyleSheet("color: #cbd5e1;")
    layout.addWidget(intro)

    task_input = QLineEdit()
    task_input.setPlaceholderText("es. Refactor del modulo workers.py")
    task_input.setStyleSheet(
        "QLineEdit { background: #1e293b; color: #f1f5f9; "
        "border: 1px solid #334155; border-radius: 10px; padding: 8px; }"
    )
    layout.addWidget(task_input)

    # Anello di progresso
    ring = ProgressRing()
    layout.addWidget(ring, alignment=Qt.AlignCenter)

    # Preset durata
    preset_row = QHBoxLayout()
    preset_row.setSpacing(8)
    preset_buttons = []

    preset_btn_style = (
        "QPushButton { background: #1e293b; color: #e2e8f0; "
        "border: 1px solid #334155; border-radius: 10px; padding: 6px 12px; } "
        "QPushButton:hover { background: #334155; } "
        "QPushButton:checked { background: #a78bfa; color: #0f172a; "
        "border-color: #a78bfa; font-weight: bold; }"
    )

    def make_preset_btn(label: str, seconds: int | None):
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setStyleSheet(preset_btn_style)
        btn._seconds = seconds  # None = custom
        preset_buttons.append(btn)
        preset_row.addWidget(btn)
        return btn

    btn_25 = make_preset_btn("25 min", 25 * 60)
    btn_5 = make_preset_btn("5 min", 5 * 60)
    btn_15 = make_preset_btn("15 min", 15 * 60)
    btn_custom = make_preset_btn("custom", None)
    btn_25.setChecked(True)
    preset_row.addStretch()
    layout.addLayout(preset_row)

    # Bottoni di controllo
    control_row = QHBoxLayout()
    start_btn = QPushButton("▶  Avvia")
    pause_btn = QPushButton("⏸  Pausa")
    stop_btn = QPushButton("⏹  Stop")

    start_btn.setStyleSheet(
        "QPushButton { background: #22d3ee; color: #0f172a; "
        "border-radius: 10px; padding: 10px 18px; font-weight: bold; } "
        "QPushButton:hover { background: #06b6d4; } "
        "QPushButton:disabled { background: #475569; color: #94a3b8; }"
    )
    pause_btn.setStyleSheet(
        "QPushButton { background: #facc15; color: #0f172a; "
        "border-radius: 10px; padding: 10px 18px; font-weight: bold; } "
        "QPushButton:hover { background: #eab308; } "
        "QPushButton:disabled { background: #475569; color: #94a3b8; }"
    )
    stop_btn.setStyleSheet(
        "QPushButton { background: #f87171; color: #0f172a; "
        "border-radius: 10px; padding: 10px 18px; font-weight: bold; } "
        "QPushButton:hover { background: #ef4444; } "
        "QPushButton:disabled { background: #475569; color: #94a3b8; }"
    )

    pause_btn.setEnabled(False)
    stop_btn.setEnabled(False)

    control_row.addStretch()
    control_row.addWidget(start_btn)
    control_row.addWidget(pause_btn)
    control_row.addWidget(stop_btn)
    control_row.addStretch()
    layout.addLayout(control_row)

    # Sezione riepilogo
    summary_label = QLabel("")
    summary_label.setStyleSheet("color: #cbd5e1; padding-top: 6px;")
    summary_label.setAlignment(Qt.AlignCenter)
    layout.addWidget(summary_label)

    history_title = QLabel("Ultime sessioni")
    history_title.setStyleSheet(
        "color: #94a3b8; font-weight: bold; padding-top: 6px;"
    )
    layout.addWidget(history_title)

    history_label = QLabel("")
    history_label.setStyleSheet(
        "color: #e2e8f0; font-family: 'Courier New', monospace; "
        "background: #0b1220; border: 1px solid #1e293b; "
        "border-radius: 10px; padding: 8px;"
    )
    history_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(history_label)

    card.add_content(box)

    # ---------- Helpers UI ----------

    def _format_mmss(seconds: int) -> str:
        s = max(0, int(seconds))
        return f"{s // 60:02d}:{s % 60:02d}"

    def refresh_history():
        sessions = recent_sessions(5)
        if not sessions:
            history_label.setText("(nessuna sessione completata ancora)")
        else:
            history_label.setText(
                "\n".join(format_session_line(s) for s in sessions)
            )
        summary = today_summary()
        plural = "i" if summary['count'] != 1 else "e"
        if summary["count"] == 0:
            summary_label.setText("Oggi nessuna sessione ancora — partiamo? 💪")
        else:
            summary_label.setText(
                f"Oggi: {summary['count']} session{plural} completate "
                f"({format_duration(summary['total_seconds'])})"
            )

    def update_ring():
        if state["duration_s"] > 0:
            elapsed = state["duration_s"] - state["remaining_s"]
            ring.set_progress(elapsed / state["duration_s"])
        ring.set_center_text(_format_mmss(state["remaining_s"]))

    def select_preset(seconds: int | None):
        # Aggiorna i bottoni
        for btn in preset_buttons:
            btn.setChecked(getattr(btn, "_seconds") == seconds)
        if seconds is None:
            # Custom: chiedi all'utente
            minutes, ok = QInputDialog.getInt(
                window, "Durata personalizzata",
                "Durata in minuti:", value=25, minValue=1, maxValue=180,
            )
            if not ok:
                # Annullato: torna su 25min default
                btn_25.setChecked(True)
                btn_custom.setChecked(False)
                seconds = 25 * 60
            else:
                seconds = minutes * 60
        state["duration_s"] = seconds
        state["remaining_s"] = seconds
        ring.set_subtitle("pronto")
        ring.set_state("idle")
        update_ring()

    # ---------- QTimer per il countdown ----------

    timer = QTimer(card)
    timer.setInterval(1000)

    def on_tick():
        if not state["running"]:
            return
        state["remaining_s"] -= 1
        update_ring()
        if state["remaining_s"] <= 0:
            on_complete()

    timer.timeout.connect(on_tick)

    # ---------- Callbacks ----------

    def on_start():
        task = task_input.text().strip()
        if not task:
            QMessageBox.warning(
                window, "Focus Timer",
                "Scrivi su cosa vuoi concentrarti prima di avviare il timer."
            )
            return
        state["task"] = task
        state["running"] = True
        state["started_at"] = datetime.now().astimezone()
        ring.set_state("running")
        ring.set_subtitle("focus 🎯")
        start_btn.setEnabled(False)
        pause_btn.setEnabled(True)
        stop_btn.setEnabled(True)
        task_input.setEnabled(False)
        for btn in preset_buttons:
            btn.setEnabled(False)
        timer.start()
        window.set_state("thinking", "focus in corso")

    def on_pause():
        if state["running"]:
            state["running"] = False
            ring.set_state("paused")
            ring.set_subtitle("in pausa")
            pause_btn.setText("▶  Riprendi")
        else:
            state["running"] = True
            ring.set_state("running")
            ring.set_subtitle("focus 🎯")
            pause_btn.setText("⏸  Pausa")

    def on_stop():
        # Sessione interrotta: registriamola come non-completata
        if state["started_at"]:
            now = datetime.now().astimezone()
            elapsed = state["duration_s"] - state["remaining_s"]
            session = {
                "started_at": state["started_at"].isoformat(),
                "ended_at": now.isoformat(),
                "duration_seconds": int(elapsed),
                "task": state["task"],
                "completed": False,
            }
            try:
                save_session(session)
            except Exception as error:
                window.add_info_message(
                    f"Errore salvataggio sessione interrotta: {error}"
                )
        reset_to_idle()
        refresh_history()
        window.set_state("idle", "in ascolto")

    def on_complete():
        timer.stop()
        state["running"] = False
        ring.set_progress(1.0)
        ring.set_state("done")
        ring.set_subtitle("fatto! ✨")
        ring.set_center_text("00:00")

        # Salva sessione completata
        now = datetime.now().astimezone()
        session = {
            "started_at": state["started_at"].isoformat() if state["started_at"] else now.isoformat(),
            "ended_at": now.isoformat(),
            "duration_seconds": state["duration_s"],
            "task": state["task"],
            "completed": True,
        }
        try:
            save_session(session)
        except Exception as error:
            window.add_info_message(f"Errore salvataggio sessione: {error}")

        # Notifica desktop (best-effort, non bloccante)
        try:
            import subprocess
            subprocess.Popen([
                "notify-send",
                "🎯 Focus Timer",
                f"Sessione completata: {state['task']}",
            ])
        except Exception:
            pass  # notify-send può non essere installato

        # Beep di sistema (best-effort)
        try:
            from PySide6.QtWidgets import QApplication
            QApplication.beep()
        except Exception:
            pass

        # Messaggio in chat
        try:
            window.add_info_message(
                f"🎯 Sessione focus completata: {state['task']} "
                f"({format_duration(state['duration_s'])})"
            )
        except Exception:
            pass

        # Reset UI dopo un attimo per godersi il "fatto!"
        QTimer.singleShot(1200, reset_to_idle)
        refresh_history()
        window.set_state("happy", "focus completato")

    def reset_to_idle():
        state["running"] = False
        state["started_at"] = None
        state["remaining_s"] = state["duration_s"]
        ring.set_state("idle")
        ring.set_subtitle("pronto")
        ring.set_progress(0.0)
        update_ring()
        start_btn.setEnabled(True)
        pause_btn.setEnabled(False)
        pause_btn.setText("⏸  Pausa")
        stop_btn.setEnabled(False)
        task_input.setEnabled(True)
        for btn in preset_buttons:
            btn.setEnabled(True)

    # ---------- Wiring ----------
    btn_25.clicked.connect(lambda: select_preset(25 * 60))
    btn_5.clicked.connect(lambda: select_preset(5 * 60))
    btn_15.clicked.connect(lambda: select_preset(15 * 60))
    btn_custom.clicked.connect(lambda: select_preset(None))
    start_btn.clicked.connect(on_start)
    pause_btn.clicked.connect(on_pause)
    stop_btn.clicked.connect(on_stop)
    task_input.returnPressed.connect(on_start)

    # Init
    update_ring()
    refresh_history()
    window.set_state("happy", "pronto per il focus")
    return card
