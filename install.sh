#!/bin/bash
set -e

echo "=== Installing PasarBackup & Restore Manager ==="
INSTALL_DIR="/opt/pasar_backup_tool"
sudo mkdir -p "$INSTALL_DIR"

GITHUB_RAW="https://raw.githubusercontent.com/Hosein21378/PasarBackupManager/main"

echo "Attempting installation from GitHub (Foreign Server Mode)..."
if curl -fsSL "$GITHUB_RAW/manager.py" -o "$INSTALL_DIR/manager.py" 2>/dev/null; then
    curl -fsSL "$GITHUB_RAW/panel_api.py" -o "$INSTALL_DIR/panel_api.py"
    curl -fsSL "$GITHUB_RAW/templates/index.html" -o "$INSTALL_DIR/templates/index.html" 2>/dev/null || mkdir -p "$INSTALL_DIR/templates"
    curl -fsSL "$GITHUB_RAW/templates/index.html" -o "$INSTALL_DIR/templates/index.html"
    sudo chmod +x "$INSTALL_DIR/manager.py"
    echo "Successfully installed directly from GitHub!"
else
    echo "GitHub unreachable (Iran Server Mode). Falling back to Central Panel / Local..."
    PANEL_BASE="${PASAR_PANEL_BASE:-http://YOUR_PANEL_IP:8080}"
    curl -fsSL "$PANEL_BASE/download/manager.py" -o "$INSTALL_DIR/manager.py"
    curl -fsSL "$PANEL_BASE/download/panel_api.py" -o "$INSTALL_DIR/panel_api.py"
    sudo chmod +x "$INSTALL_DIR/manager.py"
fi

# Create symlink for easy CLI usage
sudo ln -sf "$INSTALL_DIR/manager.py" /usr/local/bin/pasar-backup

echo "=== Installation Completed Successfully! ==="
echo "Usage:"
echo "  pasar-backup backup [-o backup.tar.gz]"
echo "  pasar-backup restore backup.tar.gz [--cleanup]"
