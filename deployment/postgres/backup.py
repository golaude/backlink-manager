"""Write a checked PostgreSQL archive and retain the most recent 14 daily files."""
from datetime import datetime, timezone
import logging
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import NamedTemporaryFile

DIRECTORY = Path("/var/backups/backlink-manager-pg")


def backup():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    archive = DIRECTORY / f"daily-{today}.dump"
    temporary = NamedTemporaryFile(dir=DIRECTORY, delete=False)
    try:
        subprocess.run(
            ["/usr/bin/pg_dump", "-w", "-Fc", "-h", "/var/run/postgresql",
             "--lock-wait-timeout=30s", "-d", "backlink_manager"],
            check=True, stdout=temporary,
        )
        os.fsync(temporary.fileno())
        temporary.close()
        subprocess.run(
            ["/usr/bin/pg_restore", "--file=/dev/null", temporary.name],
            check=True,
        )
        os.replace(temporary.name, archive)
    finally:
        temporary.close()
        Path(temporary.name).unlink(missing_ok=True)
    for previous in sorted(DIRECTORY.glob("daily-????-??-??.dump"))[:-14]:
        previous.unlink()
    return archive


if __name__ == "__main__":
    request_id = secrets.token_hex(8)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(thread)d %(name)s "
               f"request_id={request_id} %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(DIRECTORY / "backup.log")],
    )
    logger = logging.getLogger("PostgresBackup")
    try:
        logger.info("created=%s", backup())
    except Exception:
        logger.exception("Backup failed")
        raise
