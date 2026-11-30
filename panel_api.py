#!/usr/bin/env python3
"""
PasarBackup Central Panel API & Worker Node Agent
- Central API to upload backups, list nodes, trigger remote restore.
- Worker agent runs on each node, receives restore commands via HTTP/NATS.
"""

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, HTMLResponse
import uvicorn
import os
import shutil
import tarfile
import subprocess
from pathlib import Path
from typing import Optional
import sqlite3
import secrets

app = FastAPI(title="PasarBackup Central Panel API")
templates_dir = Path(__file__).parent / "templates"

@app.get("/", response_class=HTMLResponse)
async def get_dashboard():
    """Serve the advanced web management dashboard."""
    index_file = templates_dir / "index.html"
    if index_file.exists():
        return index_file.read_text(encoding="utf-8")
    return "<h3>Dashboard template not found</h3>"

@app.post("/api/cleanup")
async def api_cleanup():
    """Remove tool files and stop this panel process after the response is sent."""
    try:
        install_dir = "/opt/pasar_backup_tool"
        # ponytail: detached shell removes files then kills this process; no uninstall manifest. Add one when files grow.
        cmd = (f"sleep 2; rm -f /usr/local/bin/pasar-backup; rm -rf {install_dir}; kill {os.getpid()}")
        subprocess.Popen(cmd, shell=True, start_new_session=True)
        return {"status": "cleaned", "note": "ابزار حذف شد و پنل خاموش می‌شود"}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/update-tool")
async def api_update_tool():
    """Download the latest tool files from GitHub with cache-busting timestamp."""
    import urllib.request, time
    ts = int(time.time())
    raw = f"https://raw.githubusercontent.com/Hosein21378/PasarBackupManager/main"
    install_dir = Path("/opt/pasar_backup_tool")
    (install_dir / "templates").mkdir(parents=True, exist_ok=True)
    try:
        for fname in ["manager.py", "panel_api.py", "templates/index.html"]:
            url = f"{raw}/{fname}?t={ts}"
            with urllib.request.urlopen(url, timeout=20) as r:
                data = r.read()
            (install_dir / fname).write_bytes(data)
        os.chmod(install_dir / "manager.py", 0o755)
        # Detached supervisor: write files, then kill current process and start fresh (avoids port-rebind race)
        import subprocess, tempfile
        restart_sh = install_dir / "restart_panel.sh"
        restart_sh.write_text(f"""#!/bin/bash
set -e
INSTALL_DIR="{install_dir}"
sleep 1
if [ -f "$INSTALL_DIR/panel.pid" ]; then
    OLD=$(cat "$INSTALL_DIR/panel.pid")
    kill "$OLD" 2>/dev/null || true
    sleep 2
    kill -9 "$OLD" 2>/dev/null || true
fi
cd "$INSTALL_DIR"
nohup python3 panel_api.py > "$INSTALL_DIR/panel.log" 2>&1 &
echo $! > "$INSTALL_DIR/panel.pid"
""")
        os.chmod(restart_sh, 0o755)
        with open(install_dir / "panel.pid", "w") as f:
            f.write(str(os.getpid()))
        subprocess.Popen(["bash", str(restart_sh)], start_new_session=True)
        return {"status": "updated", "note": "پنل آپدیت شد و در حال راه‌اندازی مجدد است"}
    except Exception as e:
        raise HTTPException(500, f"update failed: {e}")




DEFAULT_DATA_DIR = Path("/var/lib/pasarguard")
LOCAL_DIR = Path.cwd()

def run_cmd(cmd, cwd=None):
    print(f"[RUN] {cmd}")
    res = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[ERROR] {cmd}\n{res.stdout}\n{res.stderr}")
        raise RuntimeError(f"Command failed: {cmd}")
    return res.stdout.strip()

def reconcile_jwt_and_secrets(target_dir: Path = LOCAL_DIR):
    """Sync JWT secret in DB and .env to ensure tokens work after restore."""
    new_secret = secrets.token_hex(32)
    db_paths = list(target_dir.glob("*.sqlite*")) + list(DEFAULT_DATA_DIR.glob("**/*.sqlite*"))
    for db_path in db_paths:
        try:
            conn = sqlite3.connect(db_path)
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jwt';")
            if cur.fetchone():
                cur.execute("UPDATE jwt SET secret_key = ? WHERE id = 1;", (new_secret,))
                if cur.rowcount == 0:
                    cur.execute("INSERT OR REPLACE INTO jwt (id, secret_key) VALUES (1, ?);", (new_secret,))
                conn.commit()
            conn.close()
        except Exception as e:
            print(f"[WARN] JWT update failed on {db_path}: {e}")
    # .env
    env_path = target_dir / ".env"
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
        new_lines = []
        found = False
        for l in lines:
            if l.startswith("JWT_SECRET_KEY="):
                new_lines.append(f"JWT_SECRET_KEY={new_secret}")
                found = True
            else:
                new_lines.append(l)
        if not found:
            new_lines.append(f"JWT_SECRET_KEY={new_secret}")
        env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

async def perform_restore(archive_path: Path):
    """Restore logic used by worker nodes."""
    scratch = Path("/tmp/pasar_restore")
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:gz") as tar:
        tar.extractall(scratch)
    # Restore data
    extracted_data = scratch / "var_lib_pasarguard"
    if extracted_data.exists():
        if DEFAULT_DATA_DIR.exists():
            shutil.rmtree(DEFAULT_DATA_DIR)
        shutil.copytree(extracted_data, DEFAULT_DATA_DIR)
    # Restore .env
    extracted_env = scratch / "env"
    if extracted_env.exists():
        shutil.copy(extracted_env, LOCAL_DIR / ".env")
    # Restore sqlite files
    for sqlite_file in scratch.glob("*.sqlite*"):
        shutil.copy(sqlite_file, LOCAL_DIR / sqlite_file.name)
    # Fix JWT mismatch
    reconcile_jwt_and_secrets(LOCAL_DIR)
    # Run migrations
    if Path("alembic.ini").exists():
        run_cmd("uv run alembic upgrade head")
    # Restart compose
    if Path("docker-compose.yml").exists():
        run_cmd("docker compose down && docker compose up -d")
    print("[INFO] Restore completed on worker node.")

@app.post("/api/upload-backup")
async def upload_backup(file: UploadFile = File(...), background_tasks: BackgroundTasks = None):
    """Upload a backup archive to central panel (stored temporarily)."""
    dest = Path(f"/tmp/uploaded_{file.filename}")
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"status": "uploaded", "filename": file.filename, "path": str(dest)}

@app.post("/api/trigger-restore")
async def trigger_restore(background_tasks: BackgroundTasks, filename: str = Form(...)):
    """Trigger restore on this node (central panel self-restore)."""
    archive = Path(f"/tmp/uploaded_{filename}")
    if not archive.exists():
        raise HTTPException(404, "Backup file not found")
    background_tasks.add_task(perform_restore, archive)
    return {"status": "restore_started"}

@app.get("/api/nodes")
async def list_nodes():
    """Placeholder: list registered worker nodes (for NATS integration)."""
    return {"nodes": []}

@app.post("/api/install-pasarguard")
async def api_install_pasarguard():
    """Trigger the official PasarGuard installation script on the server."""
    try:
        cmd = "bash <(curl -fsSL https://github.com/PasarGuard/scripts/raw/main/pasarguard.sh)"
        # Run in background via subprocess
        subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"status": "installing", "note": "دستور نصب پاسارگارد در پس‌زمینه اجرا شد"}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/migrate")
async def api_migrate():
    """Run Alembic migrations to head."""
    if not Path("alembic.ini").exists():
        raise HTTPException(404, "alembic.ini not found in working directory")
    try:
        run_cmd("uv run alembic upgrade head")
        return {"status": "migrated"}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/install.sh")
async def get_installer():
    """Serve install script locally so Iran servers can download it without GitHub sanctions."""
    script_path = Path("/root/pasar_backup_tool/install.sh")
    if script_path.exists():
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(script_path.read_text(encoding="utf-8"))
    raise HTTPException(404, "Installer not found")

@app.get("/download/{filename}")
async def download_file(filename: str):
    """Serve tool files locally for Iran servers."""
    file_path = Path(f"/root/pasar_backup_tool/{filename}")
    if file_path.exists() and filename in ["manager.py", "panel_api.py", "install.sh"]:
        from fastapi.responses import FileResponse
        return FileResponse(file_path)
    raise HTTPException(404, "File not found")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)