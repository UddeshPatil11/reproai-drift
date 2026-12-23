"""Serve a disposable SQLite backup for Chrome integration, never the live DB."""
import sqlite3
import tempfile
from pathlib import Path

import uvicorn

from backend.app import main


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="artifacts") as directory:
        path = Path(directory) / "isolated.sqlite3"
        source = sqlite3.connect("file:artifacts/drift.sqlite3?mode=ro", uri=True)
        target = sqlite3.connect(path)
        try:
            source.backup(target)
            if target.execute("SELECT count(*) FROM runs WHERE ended IS NULL OR active_trial IS NOT NULL").fetchone()[0]:
                raise RuntimeError("Wait for the local runner to become idle")
        finally:
            source.close()
            target.close()
        main.HOST = "127.0.0.1:8766"
        uvicorn.run(main.create_app(path), host="127.0.0.1", port=8766, proxy_headers=False)
