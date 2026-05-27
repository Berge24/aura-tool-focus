# aura-tool-focus

**🎯 Focus Timer** per [AURA](https://github.com/) — Local Desktop Assistant.

Un timer Pomodoro che **ricorda su cosa hai lavorato**. Avvia sessioni focalizzate,
ricevi una notifica desktop al termine, e ritrovi tutte le tue sessioni passate.

## Cosa fa

- **Timer Pomodoro** con preset 25/5/15 minuti + durata personalizzata
- **Cerchio di progresso animato** (cyan in corso → giallo in pausa → verde completato)
- **Notifica desktop** + beep + messaggio in chat AURA quando la sessione finisce
- **Persistenza locale** delle sessioni in `~/.aura/focus_sessions.json`
- **Statistiche del giorno** (quante sessioni, quanto tempo totale)
- **Storico ultime sessioni** sempre visibile nel pannello

## Integrazione con la chat di AURA

Puoi chiedere ad AURA cose come:
- "cosa ho fatto oggi?" → ti elenca le sessioni focus del giorno
- "quante sessioni focus ho fatto?" → totale storico + oggi
- "ultime sessioni" → ultime 10 sessioni
- `focus` o `pomodoro` → apre il pannello

## Installazione

1. Apri il pannello **Marketplace** in AURA (sidebar o scrivi `marketplace` in chat)
2. Seleziona **URL GitHub**
3. Incolla `https://github.com/TUO-USERNAME/aura-tool-focus`
4. **Anteprima** → **Installa** → riavvia AURA

## Disinstallazione

Marketplace → **Tool installati** → **Disinstalla** accanto a `focus`.
I dati delle sessioni in `~/.aura/focus_sessions.json` restano intatti
(non vengono cancellati dalla disinstallazione).

## Struttura del pacchetto

```
aura-tool-focus/
├── tool.json   manifest
├── logic.py    persistenza JSON + contratto AURA (run_focus, describe_focus)
├── panel.py    UI Qt con anello di progresso animato (QPainter)
└── README.md
```

## Dipendenze

Solo stdlib di Python e PySide6 (che è già richiesto da AURA).
Niente da installare con pip.

## Privacy

Tutto in locale. Le sessioni vengono salvate in `~/.aura/focus_sessions.json`
sul tuo disco. Nessuna telemetria, nessuna sincronizzazione cloud.

## Licenza

MIT.
