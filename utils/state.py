"""وضعیت هر گفتگو؛ در حافظه، با پشتیبان SQLite برای بعد از ری‌استارت."""
import json
import os
import sqlite3
from time import time

class StateStore:
    def __init__(self, ttl=7200, clock=time, path=None):
        self.ttl, self.clock, self._items = ttl, clock, {}
        self._db = None
        if path is not None:
            # نقش‌های مافیا در پایگاه داده ذخیره می‌شوند.
            fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
            os.close(fd)
            os.chmod(path, 0o600)
            self._db = sqlite3.connect(path)
            self._db.execute('CREATE TABLE IF NOT EXISTS states '
                             '(chat_id INTEGER PRIMARY KEY, updated REAL NOT NULL, data TEXT NOT NULL)')
            self._db.commit()
            for chat_id, updated, data in self._db.execute('SELECT chat_id, updated, data FROM states'):
                self._items[chat_id] = (updated, json.loads(data))
            self.cleanup()

    def get(self, chat_id):
        entry = self._items.get(chat_id)
        if entry is None:
            return None
        if self.clock() - entry[0] >= self.ttl:
            self.clear(chat_id)
            return None
        return entry[1]

    def set(self, chat_id, state):
        now = self.clock()
        self._items[chat_id] = (now, state)
        if self._db:
            with self._db:
                self._db.execute('INSERT OR REPLACE INTO states VALUES (?, ?, ?)',
                                 (chat_id, now, json.dumps(state, ensure_ascii=False)))

    def clear(self, chat_id):
        self._items.pop(chat_id, None)
        if self._db:
            with self._db:
                self._db.execute('DELETE FROM states WHERE chat_id = ?', (chat_id,))

    def cleanup(self):
        now = self.clock()
        expired = [k for k, (updated, _) in self._items.items() if now - updated >= self.ttl]
        for key in expired:
            self.clear(key)
        return len(expired)

    def close(self):
        if self._db:
            self._db.close()
            self._db = None
