# PasarBackup & Restore Manager for PasarGuard Panel

A robust, complete solution for managing backups, fixing token/JWT mismatches upon restore, and providing a Central Panel API + Worker Node support for uploading and distributing backups across servers.

---

## Features

1. **JWT & Secret Key Reconciliation**: Automatically syncs JWT secrets between the database (`jwt` table) and `.env` during restore, fixing the common issue where passwords/tokens in backups are rejected by a new server.
2. **Automatic Alembic Migrations**: Runs `alembic upgrade head` on restore so database schema mismatches (missing columns/tables) are fixed automatically.
3. **Central Panel API & Upload**: Includes a FastAPI service to upload backup files and trigger restore remotely across worker nodes.
4. **One-Line Installer**: Instant deployment.

---

## Installation on Iran Servers (Bypassing GitHub Sanctions)

Since GitHub is restricted/sanctioned on Iranian server datacenters, you can host and install the tool directly from your own central panel server using a self-hosted one-line installer:

```bash
bash <(curl -fsSL http://YOUR_PANEL_IP:8080/install.sh)
```

And update `install.sh` if needed to pull from your local panel domain/IP instead of GitHub.


---

## CLI Usage

### Create a Backup
```bash
pasar-backup backup -o my_backup.tar.gz
```

### Restore a Backup (Fixes JWT & Schema automatically)
```bash
pasar-backup restore my_backup.tar.gz
```

---

## دمو آنلاین پنل (Live Demo)
برای مشاهده پیش‌نمایش ظاهر و رابط کاربری پنل می‌توانید فایل `demo.html` را در مخزن بررسی کنید یا از طریق GitHub Pages (در صورت فعال‌سازی روی ریپازیتوری) مشاهده فرمایید:
👉 [مشاهده دمو آنلاین در گیت‌هاب](https://github.com/Hosein21378/PasarBackupManager/blob/main/demo.html)

Start the panel API:
```bash
python3 /opt/pasar_backup_tool/panel_api.py
```

- Upload backup: `POST /api/upload-backup`
- Trigger restore: `POST /api/trigger-restore`
