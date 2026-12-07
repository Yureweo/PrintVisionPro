"""Create a timestamped MySQL dump using the native mysqldump utility."""
from datetime import datetime, timezone
from pathlib import Path
import os
import shutil
import subprocess
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]


def main():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    load_dotenv(ROOT / "backend" / ".env")
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL is not set in .env.")
    parsed = urlparse(database_url)
    if parsed.scheme not in {"mysql+pymysql", "mysql"}:
        raise SystemExit("Backup helper supports MySQL URLs only.")
    executable = shutil.which("mysqldump")
    if not executable:
        raise SystemExit("mysqldump was not found. Install the native MySQL client tools.")
    database = parsed.path.lstrip("/")
    if not database:
        raise SystemExit("DATABASE_URL does not include a database name.")

    output_dir = ROOT / "backups"
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_path = output_dir / f"{database}-{stamp}.sql"
    command = [
        executable, "--host", parsed.hostname or "127.0.0.1",
        "--port", str(parsed.port or 3306),
        "--user", unquote(parsed.username or ""),
        "--default-character-set=utf8mb4", "--single-transaction",
        "--result-file", str(output_path), database,
    ]
    env = os.environ.copy()
    if parsed.password:
        env["MYSQL_PWD"] = unquote(parsed.password)
    try:
        subprocess.run(command, check=True, env=env)
    except subprocess.CalledProcessError as exc:
        output_path.unlink(missing_ok=True)
        raise SystemExit(f"mysqldump failed with exit code {exc.returncode}.") from exc
    print(f"Database backup written to {output_path}")


if __name__ == "__main__":
    main()
