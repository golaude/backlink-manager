from datetime import datetime, timezone
from pathlib import Path
import sqlite3

folder = Path('/var/backups/backlink-manager')
temporary = folder / 'next.tmp'
target = folder / datetime.now(timezone.utc).strftime('daily-%Y-%m-%d.sqlite3')
with sqlite3.connect('file:/var/lib/backlink-manager/channels.sqlite3?mode=ro', uri=True) as database:
    with sqlite3.connect(temporary) as copy:
        database.backup(copy)
        if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('SQLite backup integrity error')
temporary.replace(target)
for older in sorted(folder.glob('daily-*.sqlite3'))[:-14]:
    older.unlink()
