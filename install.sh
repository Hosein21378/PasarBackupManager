#!/bin/bash
set -e

echo "=== Installing PasarBackup & Restore Manager ==="
INSTALL_DIR="/opt/pasar_backup_tool"
sudo mkdir -p "$INSTALL_DIR"

# Copy files
sudo cp -r /root/pasar_backup_tool/* "$INSTALL_DIR/"

# Create symlink for easy CLI usage
sudo ln -sf "$INSTALL_DIR/manager.py" /usr/local/bin/pasar-backup

echo "=== Installation Completed Successfully! ==="
echo "Usage:"
echo "  pasar-backup backup [-o backup.tar.gz]"
echo "  pasar-backup restore backup.tar.gz"
echo ""
echo "To run the Central API panel:"
echo "  python3 $INSTALL_DIR/panel_api.py"
