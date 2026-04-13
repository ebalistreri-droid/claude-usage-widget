# Claude Code Usage Widget

Widget per la barra menu di macOS che mostra il consumo della finestra di 5 ore di Claude Code.

## Cosa mostra

- **🧠 45%** (verde/arancione/rosso) — percentuale della finestra 5h usata
- **🧠 $2.47** (rosso) — costo API quando la finestra e' esaurita
- **🧠 --** — nessuna sessione attiva
- **🧠 32% ↻** — aggiornamento in corso
- **🧠 32% ○** — dato non aggiornato (>5 min)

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

1. Ogni **5 minuti**, il plugin SwiftBar lancia un refresh in background
2. Il refresh apre una micro-sessione Claude Code via PTY (~30 sec)
3. La statusLine hook cattura i `rate_limits` dal server e li scrive su `~/.claude/usage-status.json`
4. Il plugin legge il file e mostra il widget (istantaneo, <100ms)
5. Se hai una sessione CLI interattiva aperta, i dati si aggiornano in tempo reale

**Nota**: ogni refresh consuma una quantita' minima di token (~60 token freschi, il resto e' cache).

## File installati

| File | Posizione |
|------|-----------|
| statusLine hook | `~/.claude/hooks/statusline-widget.py` |
| PTY refresh | `~/.claude/hooks/refresh-usage.py` |
| SwiftBar plugin | `~/Library/Application Support/SwiftBar/Plugins/claude-usage.5m.py` |
| Config | `statusLine` aggiunto a `~/.claude/settings.json` |

## Disinstallazione

```bash
rm ~/.claude/hooks/statusline-widget.py ~/.claude/hooks/refresh-usage.py
rm ~/Library/Application\ Support/SwiftBar/Plugins/claude-usage.5m.py
rm ~/.claude/usage-status.json
# Rimuovi "statusLine" da ~/.claude/settings.json
# Opzionale: brew uninstall --cask swiftbar
```
