#!/bin/bash
set -e

echo "=== Installing PasarBackup & Restore Manager ==="
INSTALL_DIR="/opt/pasar_backup_tool"
sudo mkdir -p "$INSTALL_DIR"

# Download from local panel (bypasses GitHub sanctions on Iran servers)
PANEL_BASE="${PASAR_PANEL_BASE:-http://YOUR_PANEL_IP:8080}"
echo "Downloading from panel: $PANEL_BASE"

curl -fsSL "$PANEL_BASE/install.sh" | bash -s -- --install-dir "$INSTALL_DIR" 2>/dev/null || {
    # Fallback: direct file downloads
    curl -fsSL "$PANEL_BASE/download/install.sh" -o /tmp/pg_install.sh
    curl -fsSL "$PANEL_BASE/download/manager.py" -o /tmp/manager.py
    curl -fsSL "$PANEL_BASE/download/panel_api.py" -o /tmp/panel_api.py
    sudo cp /tmp/pg_install.sh "$INSTALL_DIR/install.sh"
    sudo cp /tmp/manager.py "$INSTALL_DIR/manager.py"
    sudo cp /tmp/panel_api.py "$INSTALL_DIR/panel_api.py"
    sudo chmod +x "$INSTALL_DIR/install.sh" "$INSTALL_DIR/manager.py"
}

# Create symlink for easy CLI usage
sudo ln -sf "$INSTALL_DIR/manager.py" /usr/local/bin/pasar-backup

echo "=== Installation Completed Successfully! ==="
echo "Usage:"
echo "  pasar-backup backup [-o backup.tar.gz]"
echo "  pasar-backup restore backup.tar.gz"
echo ""
echo "To run the Central API panel:"
echo "  python3 $INSTALL_DIR/panel_api.py"
