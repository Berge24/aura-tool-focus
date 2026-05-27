"""
Logica del tool Focus Timer per AURA.

Contiene:
  - Persistenza JSON in ~/.aura/focus_sessions.json
  - Formattazione delle sessioni
  - Contratto AURA: describe_focus(), run_focus(user_input)

Schema di una sessione salvata:
    {
        "started_at": "2026-05-27T13:24:18+02:00",
        "ended_at":   "2026-05-27T13:49:18+02:00",
        "duration_seconds": 1500,
        "task": "Refactor del modulo workers.py",
        "completed": true
    }
"""

from __future__ import annotations

import json
from datetime import datetime, date
from pathlib import Path


# ============================================================
# Persistenza
# ============================================================

SESSIONS_FILE = Path.home() / ".aura" / "focus_sessions.json"


def _ensure_dir() -> None:
    SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)


def load_sessions() -> list[dict]:
    """Legge il file JSON. Ritorna [] se non esiste o è corrotto."""
    if not SESSIONS_FILE.exists():
        return []
    try:
        with SESSIONS_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        return []
    except Exception:
        # File corrotto: non rompiamo nulla.
        return []


def save_session(session: dict) -> None:
    """Appende una sessione e riscrive il file."""
    _ensure_dir()
    sessions = load_sessions()
    sessions.append(session)
    with SESSIONS_FILE.open("w", encoding="utf-8") as f:
        json.dump(sessions, f, indent=2, ensure_ascii=False)


# ============================================================
# Query
# ============================================================

def _parse_iso(s: str) -> datetime | None:
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def sessions_today() -> list[dict]:
    """Solo le sessioni completate oggi (data locale)."""
    today = date.today()
    result = []
    for s in load_sessions():
        if not s.get("completed"):
            continue
        ts = _parse_iso(s.get("started_at", ""))
        if ts and ts.date() == today:
            result.append(s)
    return result


def today_summary() -> dict:
    """Riepilogo: numero sessioni + secondi totali."""
    today = sessions_today()
    total = sum(int(s.get("duration_seconds", 0)) for s in today)
    return {"count": len(today), "total_seconds": total}


def recent_sessions(n: int = 5) -> list[dict]:
    """Ultime n sessioni completate, dalla più recente."""
    completed = [s for s in load_sessions() if s.get("completed")]
    def _key(s: dict):
        ts = _parse_iso(s.get("started_at", ""))
        return ts or datetime.min
    completed.sort(key=_key, reverse=True)
    return completed[:n]


# ============================================================
# Formattazione
# ============================================================

def format_duration(seconds: int) -> str:
    """1500 -> '25min', 90 -> '1min', 3700 -> '1h 1min'."""
    s = max(0, int(seconds))
    if s < 60:
        return f"{s}s"
    minutes = s // 60
    if minutes < 60:
        return f"{minutes}min"
    hours = minutes // 60
    rem = minutes % 60
    if rem == 0:
        return f"{hours}h"
    return f"{hours}h {rem}min"


def format_session_line(s: dict) -> str:
    """'✓ 13:24  25min  Refactor workers.py'"""
    ts = _parse_iso(s.get("started_at", ""))
    when = ts.strftime("%H:%M") if ts else "--:--"
    dur = format_duration(int(s.get("duration_seconds", 0)))
    task = (s.get("task") or "(senza descrizione)").strip()
    if len(task) > 60:
        task = task[:57] + "..."
    mark = "✓" if s.get("completed") else "✗"
    return f"{mark} {when}  {dur:>6}  {task}"


# ============================================================
# Contratto AURA: describe_focus + run_focus
# ============================================================

def describe_focus() -> str:
    return (
        "Focus Timer — Sessioni Pomodoro con memoria.\n"
        "Scrivi su cosa vuoi concentrarti, scegli la durata (25/5/15 min o\n"
        "personalizzata) e premi Avvia. A fine sessione vedi una notifica\n"
        "e la sessione viene salvata in locale (~/.aura/focus_sessions.json).\n"
        "Esempi di domande: 'cosa ho fatto oggi?', 'quante sessioni focus\n"
        "ho fatto?', 'ultime sessioni'."
    )


def _today_recap() -> str:
    summary = today_summary()
    if summary["count"] == 0:
        return "Oggi non hai ancora completato nessuna sessione focus. 💪"
    sessions = sessions_today()
    plural = "i" if summary['count'] != 1 else "e"
    lines = [
        f"🎯 Oggi hai completato {summary['count']} session{plural} focus "
        f"({format_duration(summary['total_seconds'])}):",
        "",
    ]
    for s in sessions:
        lines.append("  " + format_session_line(s))
    return "\n".join(lines)


def _recent_recap(n: int = 10) -> str:
    sessions = recent_sessions(n)
    if not sessions:
        return "Non ci sono ancora sessioni focus registrate. Apri il pannello e iniziane una!"
    lines = [f"🎯 Ultime {len(sessions)} sessioni focus:", ""]
    for s in sessions:
        lines.append("  " + format_session_line(s))
    return "\n".join(lines)


def run_focus(user_input: str) -> str:
    """Risposta testuale a una richiesta. Riconosce domande comuni."""
    text = (user_input or "").strip().lower()

    if not text:
        return _today_recap()

    if any(k in text for k in ["oggi", "today", "giornata"]):
        return _today_recap()

    if any(k in text for k in ["ultim", "recenti", "storia", "history", "registro", "log"]):
        return _recent_recap()

    if any(k in text for k in ["quante", "quanto", "totale", "stats", "statistiche"]):
        all_sessions = [s for s in load_sessions() if s.get("completed")]
        total_seconds = sum(int(s.get("duration_seconds", 0)) for s in all_sessions)
        today = today_summary()
        return (
            f"📊 Sessioni focus completate:\n"
            f"  • Oggi: {today['count']} ({format_duration(today['total_seconds'])})\n"
            f"  • Totale storico: {len(all_sessions)} "
            f"({format_duration(total_seconds)})"
        )

    return _today_recap()
