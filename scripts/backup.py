#!/usr/bin/env python3
"""Back up and restore the Survey Hub database.

    python scripts/backup.py backup  [--out backups/]
    python scripts/backup.py verify  FILE
    python scripts/backup.py restore FILE --yes

Uses pg_dump / pg_restore (PostgreSQL client tools, same major version as the server) and
DATABASE_URL from the environment or .env. Each backup gets a .sha256 file; restore refuses a
file whose checksum does not match. The password is passed through PGPASSWORD, never on the
command line.

With Docker Compose and no local client tools:
    docker compose exec -T db pg_dump -U surveyhub -Fc surveyhub > backups/surveyhub.dump
    docker compose exec -T db pg_restore -U surveyhub -d surveyhub --clean --if-exists < FILE

Backups contain your profile facts and earnings. Keep them somewhere private.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        env = ROOT / ".env"
        if env.exists():
            for line in env.read_text().splitlines():
                if line.startswith("DATABASE_URL="):
                    url = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not url:
        sys.exit("DATABASE_URL is not set (environment or .env).")
    return url


def libpq_args(url: str) -> tuple[list[str], dict[str, str]]:
    """postgresql+psycopg://user:pw@host:port/db -> (pg_dump args, env with PGPASSWORD)."""
    parts = urlsplit(url)
    if not parts.scheme.startswith("postgresql"):
        raise ValueError("Only PostgreSQL URLs are supported")
    db = parts.path.lstrip("/")
    if not db:
        raise ValueError("The URL has no database name")
    args = ["-h", parts.hostname or "localhost", "-p", str(parts.port or 5432), "-d", unquote(db)]
    if parts.username:
        args += ["-U", unquote(parts.username)]
    env = dict(os.environ)
    if parts.password:
        env["PGPASSWORD"] = unquote(parts.password)
    return args, env


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        sys.exit(f"{name} not found. Install the PostgreSQL client tools, or use the Docker "
                 "commands in this script's help.")
    return found


def backup(out_dir: Path) -> Path:
    args, env = libpq_args(database_url())
    out_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(out_dir, 0o700)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = out_dir / f"surveyhub-{stamp}.dump"
    subprocess.run(
        [tool("pg_dump"), "--format=custom", "--no-owner", "--file", str(target), *args],
        env=env,
        check=True,
    )
    os.chmod(target, 0o600)
    digest = sha256(target)
    Path(f"{target}.sha256").write_text(f"{digest}  {target.name}\n")
    print(f"Backup written: {target} ({target.stat().st_size} bytes, sha256 {digest[:12]}…)")
    return target


def verify(file: Path) -> None:
    sidecar = Path(f"{file}.sha256")
    if not file.exists():
        sys.exit(f"{file} does not exist")
    if not sidecar.exists():
        sys.exit(f"Missing checksum file {sidecar}; refusing to trust this backup.")
    expected = sidecar.read_text().split()[0]
    if sha256(file) != expected:
        sys.exit("Checksum mismatch: the backup is damaged or was changed.")
    listing = subprocess.run(
        [tool("pg_restore"), "--list", str(file)], capture_output=True, text=True, check=True
    )
    tables = sum(1 for line in listing.stdout.splitlines() if " TABLE DATA " in line)
    print(f"OK: checksum matches, {tables} tables with data.")


def restore(file: Path, yes: bool) -> None:
    verify(file)
    if not yes:
        sys.exit("Restore replaces the current data. Run again with --yes to continue.")
    args, env = libpq_args(database_url())
    subprocess.run(
        [tool("pg_restore"), "--clean", "--if-exists", "--no-owner", "--single-transaction",
         *args, str(file)],
        env=env,
        check=True,
    )
    print("Restore finished. Restart the backend.")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--out", type=Path, default=ROOT / "backups")
    v = sub.add_parser("verify")
    v.add_argument("file", type=Path)
    r = sub.add_parser("restore")
    r.add_argument("file", type=Path)
    r.add_argument("--yes", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "backup":
        backup(a.out)
    elif a.cmd == "verify":
        verify(a.file)
    else:
        restore(a.file, a.yes)


if __name__ == "__main__":
    main()
