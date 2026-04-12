# Claude Code Usage Widget

Widget per la barra menu di macOS che mostra il consumo della finestra di 5 ore di Claude Code.

## Cosa mostra

- **🧠 45%** (verde/arancione/rosso) — percentuale della finestra 5h usata
- **🧠 $2.47** (rosso) — costo API quando la finestra e' esaurita
- **🧠 --** — nessuna sessione attiva

Click sul widget per vedere: finestra 7 giorni, tempo al reset, costo sessione.

I dati sono **account-wide**: includono il consumo da tutti i dispositivi (desktop app, CLI, altri computer).

## Installazione

```bash
git clone <repo-url> claude-usage-widget
cd claude-usage-widget
./install.sh
```

Dopo l'installazione, apri una sessione Claude Code interattiva almeno una volta per attivare il workspace trust:

```bash
claude
```

## Requisiti

- macOS
- Homebrew
- Claude Code CLI (`~/.local/bin/claude`)

## Come funziona

1. Un **statusLine hook** in Claude Code scrive i rate limits su `~/.claude/usage-status.json` ogni 30 secondi durante sessioni interattive
2. Un **plugin SwiftBar** legge quel file e mostra il widget nella barra menu
3. Se i dati sono vecchi (>5 min), il plugin apre automaticamente una micro-sessione CLI per ottenere dati freschi

## File installati

| File | Posizione |
|------|-----------|
| statusLine hook | `~/.claude/hooks/statusline-widget.py` |
| PTY refresh | `~/.claude/hooks/refresh-usage.py` |
| SwiftBar plugin | `~/Library/Application Support/SwiftBar/Plugins/claude-usage.1m.py` |
| Config | `statusLine` aggiunto a `~/.claude/settings.json` |

## Disinstallazione

```bash
rm ~/.claude/hooks/statusline-widget.py ~/.claude/hooks/refresh-usage.py
rm ~/Library/Application\ Support/SwiftBar/Plugins/claude-usage.1m.py
rm ~/.claude/usage-status.json
# Rimuovi "statusLine" da ~/.claude/settings.json
# Opzionale: brew uninstall --cask swiftbar
```
