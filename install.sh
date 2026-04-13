#!/bin/bash
set -e

echo "=== Claude Code Usage Widget - Installer ==="
echo ""

# Check macOS
if [[ "$(uname)" != "Darwin" ]]; then
    echo "Errore: questo widget funziona solo su macOS."
    exit 1
fi

# Check brew
if ! command -v brew &>/dev/null; then
    echo "Errore: Homebrew non trovato. Installalo da https://brew.sh"
    exit 1
fi

# Check claude CLI
if [[ ! -f "$HOME/.local/bin/claude" ]]; then
    echo "Errore: Claude Code CLI non trovato in ~/.local/bin/claude"
    echo "Installalo da: https://docs.anthropic.com/en/docs/claude-code"
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 1. Install SwiftBar
if [[ ! -d "/Applications/SwiftBar.app" ]]; then
    echo "[1/6] Installando SwiftBar..."
    brew install --cask swiftbar
else
    echo "[1/6] SwiftBar gia installato."
fi

# 2. Copy hooks
echo "[2/6] Copiando hook scripts..."
mkdir -p "$HOME/.claude/hooks"
cp "$SCRIPT_DIR/statusline-widget.py" "$HOME/.claude/hooks/"
cp "$SCRIPT_DIR/refresh-usage.py" "$HOME/.claude/hooks/"
chmod +x "$HOME/.claude/hooks/statusline-widget.py"
chmod +x "$HOME/.claude/hooks/refresh-usage.py"

# 3. Copy SwiftBar plugin
echo "[3/6] Copiando plugin SwiftBar..."
mkdir -p "$HOME/Library/Application Support/SwiftBar/Plugins"
cp "$SCRIPT_DIR/claude-usage.5m.py" "$HOME/Library/Application Support/SwiftBar/Plugins/"
chmod +x "$HOME/Library/Application Support/SwiftBar/Plugins/claude-usage.5m.py"

# 4. Merge statusLine config into settings.json
echo "[4/6] Configurando statusLine in settings.json..."
SETTINGS="$HOME/.claude/settings.json"
python3 - "$SETTINGS" << 'PYEOF'
import json, sys, os

settings_path = sys.argv[1]
hook_path = os.path.expanduser("~/.claude/hooks/statusline-widget.py")

statusline_config = {
    "type": "command",
    "command": f"python3 {hook_path}",
    "refreshInterval": 10
}

if os.path.isfile(settings_path):
    with open(settings_path) as f:
        settings = json.load(f)
else:
    settings = {}

if "statusLine" in settings:
    print("  statusLine gia presente, aggiornamento...")

settings["statusLine"] = statusline_config

tmp = settings_path + ".tmp"
with open(tmp, "w") as f:
    json.dump(settings, f, indent=2)
    f.write("\n")
os.replace(tmp, settings_path)
print("  settings.json aggiornato.")
PYEOF

# 5. Configure SwiftBar plugin directory
echo "[5/6] Configurando SwiftBar..."
defaults write com.ameba.SwiftBar PluginDirectory "$HOME/Library/Application Support/SwiftBar/Plugins"

# 6. Launch SwiftBar
echo "[6/6] Avviando SwiftBar..."
killall SwiftBar 2>/dev/null || true
sleep 1
open -a SwiftBar

echo ""
echo "=== Installazione completata! ==="
echo ""
echo "Il widget apparira nella barra menu come: 🧠 XX%"
echo ""
echo "IMPORTANTE: per attivare la statusLine hook, apri una sessione"
echo "Claude Code interattiva da terminale almeno una volta:"
echo ""
echo "    claude"
echo ""
echo "Accetta il dialogo di workspace trust, poi il widget si"
echo "aggiornera automaticamente ogni 5 minuti."
