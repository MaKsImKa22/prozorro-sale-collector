"""Сховище в SQLite: один рядок на аукціон + історія зміни статусів."""

import csv
import sqlite3

FIELDS = [
    "auction_id", "procedure_id", "status", "selling_method", "title", "amount",
    "currency", "tender_attempts", "previous_auction_id", "auction_start",
    "date_published", "date_modified", "source_url", "api_url",
]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS lots (
    {", ".join(f"{name} TEXT" if name != "auction_id" else "auction_id TEXT PRIMARY KEY" for name in FIELDS)}
);
CREATE TABLE IF NOT EXISTS status_history (
    auction_id TEXT NOT NULL,
    status TEXT,
    date_modified TEXT,
    UNIQUE (auction_id, status)
);
"""


class Storage:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def save(self, record):
        """Додає або оновлює лот. Повертає 'new', 'updated' або 'unchanged'.

        Дублікатом вважаємо той самий auctionId. Старішу версію (менший dateModified)
        не записуємо поверх новішої."""
        row = self.db.execute(
            "SELECT date_modified FROM lots WHERE auction_id = ?", (record["auction_id"],)
        ).fetchone()
        if row and (row["date_modified"] or "") >= (record["date_modified"] or ""):
            return "unchanged"

        values = [record.get(name) for name in FIELDS]
        placeholders = ", ".join("?" for _ in FIELDS)
        self.db.execute(f"INSERT OR REPLACE INTO lots ({', '.join(FIELDS)}) VALUES ({placeholders})", values)
        self.db.execute(
            "INSERT OR IGNORE INTO status_history (auction_id, status, date_modified) VALUES (?, ?, ?)",
            (record["auction_id"], record["status"], record["date_modified"]),
        )
        self.db.commit()
        return "updated" if row else "new"

    def get(self, auction_id):
        row = self.db.execute("SELECT * FROM lots WHERE auction_id = ?", (auction_id,)).fetchone()
        return dict(row) if row else None

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM lots").fetchone()[0]

    def status_history(self, auction_id):
        rows = self.db.execute(
            "SELECT status, date_modified FROM status_history WHERE auction_id = ? ORDER BY date_modified",
            (auction_id,),
        )
        return [dict(row) for row in rows]

    def export_csv(self, path, status=None):
        """CSV для перегляду або імпорту в Airtable / Google Sheets."""
        query, params = "SELECT * FROM lots", ()
        if status:
            query, params = "SELECT * FROM lots WHERE status = ?", (status,)
        rows = self.db.execute(query + " ORDER BY date_modified", params).fetchall()
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row))
        return len(rows)
