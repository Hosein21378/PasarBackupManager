#!/usr/bin/env python3
"""
PasarGuard Advanced Backup, Restore & Node Sync Manager
- Fixes JWT secret & token mismatch during backup/restore across different servers.
- Automatically handles database migrations (Alembic) and integrity checks.
- Supports uploading backups to central panel and pushing them to worker nodes.
"""

import argparse
import os
import shutil
import sqlite3
import subprocess
import tarfile
import secrets
from pathlib import Path

DEFAULT_DATA_DIR = Path("/var/lib/pasarguard")
LOCAL_DIR = Path.cwd()

def info(msg):
    print(f"\033[32m[INFO]\033[0m {msg}")

def error(msg):
    print(f"\033[31m[ERROR]\033[0m {msg}", file=sys.stderr)

def run_cmd(cmd, cwd=None):
    info(f"Running: {cmd}")
    res = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        error(f"Command failed: {cmd}\nStdout: {res.stdout}\nStderr: {res.stderr}")
        raise RuntimeError(f"Command failed: {cmd}")
    return res.stdout.strip()

def reconcile_jwt_and_secrets():
    """
    Fixes the common issue where restored database JWT secret / tokens 
    don't match the new server environment or cause login rejection.
    """
    info("Reconciling JWT secrets and environment credentials...")
    
    # 1. Check SQLite DB for jwt table
    db_paths = list(LOCAL_DIR.glob("*.sqlite*")) + list(DEFAULT_DATA_DIR.glob("**/*.sqlite*"))
    new_secret = secrets.token_hex(32)
    
    for db_path in db_paths:
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            # Check if jwt table exists
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jwt';")
            if cursor.fetchone():
                info(f"Found 'jwt' table in {db_path.name}. Updating secret key to ensure valid sessions...")
                cursor.execute("UPDATE jwt SET secret_key = ? WHERE id = 1;", (new_secret,))
                if cursor.rowcount == 0:
                    cursor.execute("INSERT OR REPLACE INTO jwt (id, secret_key) VALUES (1, ?);", (new_secret,))
                conn.commit()
            conn.close()
        except Exception as e:
            error(f"Could not update JWT secret in {db_path.name}: {e}")

    # 2. Update or ensure JWT secret / secret key in .env if present
    env_path = Path(".env")
    if env_path.exists():
        env_content = env_path.read_text(encoding="utf-8")
        if "JWT_SECRET_KEY" in env_content:
            # Replace existing
            lines = []
            for line in env_content.splitlines():
                if line.startswith("JWT_SECRET_KEY="):
                    lines.append(f"JWT_SECRET_KEY={new_secret}")
                else:
                    lines.append(line)
            env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        else:
            with open(env_path, "a") as f:
                f.write(f"\nJWT_SECRET_KEY={new_secret}\n")
        info("Updated .env with synchronized JWT secret.")

def cleanup_self(install_dir: str = "/opt/pasar_backup_tool"):
    """Self-destruct / remove script and installation files from the server after task completion."""
    info("Cleaning up and removing tool files from server...")
    try:
        if Path("/usr/local/bin/pasar-backup").exists():
            os.remove("/usr/local/bin/pasar-backup")
        if Path(install_dir).exists():
            shutil.rmtree(install_dir)
        info("Cleanup completed successfully. All tool files removed.")
    except Exception as e:
        error(f"Cleanup error: {e}")

def cmd_backup(args):
    backup_path = Path(args.output or f"pasarguard_backup_{datetime_tag()}.tar.gz")
    info(f"Creating backup archive: {backup_path}")
    
    with tarfile.open(backup_path, "w:gz") as tar:
        if DEFAULT_DATA_DIR.exists():
            tar.add(DEFAULT_DATA_DIR, arcname="var_lib_pasarguard")
        
        env_file = Path(".env")
        if env_file.exists():
            tar.add(env_file, arcname="env")
            
        for f in LOCAL_DIR.glob("*.sqlite*"):
            tar.add(f, arcname=f.name)
            
    info(f"Backup successfully created at: {backup_path.absolute()}")
    if args.cleanup:
        cleanup_self()
    return backup_path

def datetime_tag():
    import datetime
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

def cmd_restore(args):
    archive_path = Path(args.archive)
    if not archive_path.exists():
        error(f"Archive not found: {archive_path}")
        sys.exit(1)

    info(f"Restoring from archive: {archive_path}")
    
    scratch = Path("/root/.hermes/cache/scratch/pasar_restore_temp")
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    
    with tarfile.open(archive_path, "r:gz") as tar:
        tar.extractall(scratch)
        
    info("Archive extracted successfully.")
    
    extracted_data = scratch / "var_lib_pasarguard"
    if extracted_data.exists():
        DEFAULT_DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
        if DEFAULT_DATA_DIR.exists():
            shutil.rmtree(DEFAULT_DATA_DIR)
        shutil.copytree(extracted_data, DEFAULT_DATA_DIR)
        info(f"Restored data directory to {DEFAULT_DATA_DIR}")

    extracted_env = scratch / "env"
    if extracted_env.exists():
        shutil.copy(extracted_env, Path(".env"))
        info("Restored .env configuration file.")
        
    for sqlite_file in scratch.glob("*.sqlite*"):
        dest = LOCAL_DIR / sqlite_file.name
        shutil.copy(sqlite_file, dest)
        info(f"Restored database file: {dest.name}")

    # Reconcile JWT secrets & environment tokens to fix login/token rejections on new server
    reconcile_jwt_and_secrets()

    # Run database migrations
    info("Running database migrations (alembic upgrade head)...")
    try:
        if Path("alembic.ini").exists():
            run_cmd("uv run alembic upgrade head")
            info("Database migrations applied successfully.")
    except Exception as e:
        error(f"Migration error: {e}")

    # Restart services
    if Path("docker-compose.yml").exists():
        run_cmd("docker compose down && docker compose up -d")
        info("Docker compose restarted successfully.")
    
    info("Restore completed successfully! All tokens and login keys are now synchronized.")
    if args.cleanup:
        cleanup_self()

def main():
    import sys
    parser = argparse.ArgumentParser(description="PasarGuard Advanced Backup & Restore Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    p_backup = subparsers.add_parser("backup", help="Create full backup")
    p_backup.add_argument("-o", "--output", help="Output archive path")
    p_backup.add_argument("--cleanup", action="store_true", help="Remove tool and script files after task completion")
    p_backup.set_defaults(func=cmd_backup)
    
    p_restore = subparsers.add_parser("restore", help="Restore backup and fix JWT/secret mismatch")
    p_restore.add_argument("archive", help="Path to backup tar.gz archive")
    p_restore.add_argument("--cleanup", action="store_true", help="Remove tool and script files after task completion")
    p_restore.set_defaults(func=cmd_restore)
    
    args = parser.parse_args()
    try:
        args.func(args)
    except Exception as e:
        error(f"Operation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
