#!/bin/bash
set -e

echo "=== Installing PasarBackup & Restore Manager ==="
INSTALL_DIR="/opt/pasar_backup_tool"
sudo mkdir -p "$INSTALL_DIR"
sudo mkdir -p "$INSTALL_DIR/templates"

GITHUB_RAW="https://raw.githubusercontent.com/Hosein21378/PasarBackupManager/main"

echo "Attempting installation from GitHub (Foreign Server Mode)..."
if curl -fsSL "$GITHUB_RAW/manager.py" -o "$INSTALL_DIR/manager.py" 2>/dev/null; then
    curl -fsSL "$GITHUB_RAW/panel_api.py" -o "$INSTALL_DIR/panel_api.py"
    curl -fsSL "$GITHUB_RAW/templates/index.html" -o "$INSTALL_DIR/templates/index.html"
    sudo chmod +x "$INSTALL_DIR/manager.py"
    echo "Successfully installed directly from GitHub!"
else
    echo "GitHub unreachable. Falling back to Central Panel..."
    PANEL_BASE="${PASAR_PANEL_BASE:-http://YOUR_PANEL_IP:8080}"
    curl -fsSL "$PANEL_BASE/download/manager.py" -o "$INSTALL_DIR/manager.py"
    curl -fsSL "$PANEL_BASE/download/panel_api.py" -o "$INSTALL_DIR/panel_api.py"
    curl -fsSL "$PANEL_BASE/download/templates/index.html" -o "$INSTALL_DIR/templates/index.html" 2>/dev/null || true
    sudo chmod +x "$INSTALL_DIR/manager.py"
fi

# Create symlink for easy CLI usage
sudo ln -sf "$INSTALL_DIR/manager.py" /usr/local/bin/pasar-backup

# Get server IPv4 explicitly (fallback to hostname/ifconfig)
SERVER_IP=$(curl -4 -s --connect-timeout 3 ifconfig.me || hostname -I | grep -oE '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' | head -n 1)
[ -z "$SERVER_IP" ] && SERVER_IP="YOUR_SERVER_IP"

# Automatically start panel via nohup so user doesn't even need manual start
nohup python3 "$INSTALL_DIR/panel_api.py" > "$INSTALL_DIR/panel.log" 2>&1 &
sleep 1

echo ""
echo "======================================================"
echo " ✅ نصب و راه‌اندازی پنل با موفقیت انجام شد!"
echo "======================================================"
echo " 📂 مسیر نصب: $INSTALL_DIR"
echo " 🛠️ دستور مدیریت CLI:"
echo "    pasar-backup backup [-o backup.tar.gz]"
echo "    pasar-backup restore backup.tar.gz [--cleanup]"
echo ""
echo " 🌐 پنل تحت وب به صورت خودکار در پس‌زمینه اجرا شد!"
echo "    🔗 لینک ورود به پنل تحت وب:"
echo "    http://$SERVER_IP:8080"
echo "======================================================"
