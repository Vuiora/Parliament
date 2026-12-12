"""User-owned project requirements, separate from votes and model-editable files."""

import hashlib
import os
import sqlite3
from contextlib import closing
from pathlib import Path


DATABASE = Path(__file__).resolve().parents[1] / ".parliament" / "constitutions.sqlite3"


class Constitution:
    def __init__(self, root, database=None):
        self.project = os.path.normcase(str(Path(root).resolve()))
        self.database = database or DATABASE

    @staticmethod
    def snapshot(text):
        return {"text": text, "revision": hashlib.sha256(text.encode()).hexdigest()}

    def _current(self, db):
        row = db.execute("SELECT body FROM requirements WHERE project = ?", (self.project,)).fetchone()
        return self.snapshot(row[0] if row else "")

    def read(self):
        if not self.database.exists():
            return self.snapshot("")
        with closing(sqlite3.connect(self.database)) as db:
            return self._current(db)

    def write(self, text, revision):
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS requirements (project TEXT PRIMARY KEY, body TEXT NOT NULL)")
            db.execute("BEGIN IMMEDIATE")
            if revision != self._current(db)["revision"]:
                raise ValueError("项目宪法已更新，请重新载入并核对最新内容")
            if text:
                db.execute("INSERT OR REPLACE INTO requirements VALUES (?, ?)", (self.project, text))
            else:
                db.execute("DELETE FROM requirements WHERE project = ?", (self.project,))
        return self.snapshot(text)
