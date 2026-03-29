"""
SQLite-based structured data store for Agentic Node.

Handles queryable data: financial transactions, contacts, calendar events,
file metadata, and connection configs. SQLite is chosen because:
- Free, zero-config, no server needed
- Single-file database (fully portable, backs up with a copy)
- Perfect for single-user local-first architecture
- Supports complex SQL queries for aggregation, graphing, filtering
"""

import sqlite3
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

logger = logging.getLogger("agentic-node.structured_db")

DB_SCHEMA = """
-- Data source connections (the Connections Dashboard)
CREATE TABLE IF NOT EXISTS connections (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    connector_type TEXT NOT NULL,  -- 'local_folder', 'cloud_storage', 'email', 'calendar', 'banking', 'contacts'
    config TEXT NOT NULL DEFAULT '{}',  -- JSON config (paths, OAuth tokens, API keys - encrypted later)
    status TEXT NOT NULL DEFAULT 'disconnected',  -- 'connected', 'disconnected', 'syncing', 'error'
    last_sync TEXT,
    item_count INTEGER DEFAULT 0,
    storage_bytes INTEGER DEFAULT 0,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- File metadata index (for all ingested files across all sources)
CREATE TABLE IF NOT EXISTS file_index (
    id TEXT PRIMARY KEY,
    connection_id TEXT,
    file_path TEXT NOT NULL,
    file_name TEXT NOT NULL,
    file_type TEXT,  -- 'pdf', 'docx', 'txt', 'csv', 'image', 'audio', 'video'
    size_bytes INTEGER DEFAULT 0,
    content_hash TEXT,  -- For dedup and change detection
    indexed_in_faiss INTEGER DEFAULT 0,  -- Whether text is in vector store
    indexed_in_db INTEGER DEFAULT 0,  -- Whether structured data extracted
    last_modified TEXT,
    created_at TEXT NOT NULL,
    metadata TEXT DEFAULT '{}',  -- JSON for extra metadata (EXIF, etc.)
    FOREIGN KEY (connection_id) REFERENCES connections(id)
);

-- Contacts (from email, phone, social)
CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY,
    connection_id TEXT,
    full_name TEXT,
    first_name TEXT,
    last_name TEXT,
    email TEXT,
    phone TEXT,
    birthday TEXT,
    address TEXT,
    company TEXT,
    notes TEXT,
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES connections(id)
);

-- Calendar events
CREATE TABLE IF NOT EXISTS calendar_events (
    id TEXT PRIMARY KEY,
    connection_id TEXT,
    title TEXT NOT NULL,
    description TEXT,
    start_time TEXT NOT NULL,
    end_time TEXT,
    location TEXT,
    attendees TEXT DEFAULT '[]',  -- JSON array
    is_recurring INTEGER DEFAULT 0,
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES connections(id)
);

-- Financial transactions (bank, investment)
CREATE TABLE IF NOT EXISTS transactions (
    id TEXT PRIMARY KEY,
    connection_id TEXT,
    account_name TEXT,
    date TEXT NOT NULL,
    description TEXT,
    amount REAL NOT NULL,
    currency TEXT DEFAULT 'USD',
    category TEXT,
    transaction_type TEXT,  -- 'debit', 'credit', 'transfer'
    balance_after REAL,
    metadata TEXT DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES connections(id)
);

-- Create indexes for common queries
CREATE INDEX IF NOT EXISTS idx_file_connection ON file_index(connection_id);
CREATE INDEX IF NOT EXISTS idx_file_type ON file_index(file_type);
CREATE INDEX IF NOT EXISTS idx_contacts_name ON contacts(full_name);
CREATE INDEX IF NOT EXISTS idx_contacts_email ON contacts(email);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_transactions_account ON transactions(account_name);
CREATE INDEX IF NOT EXISTS idx_calendar_start ON calendar_events(start_time);
"""


class StructuredDB:
    """SQLite database for structured personal data."""

    def __init__(self, db_path: str):
        self.db_path = Path(db_path) / "agentic_node.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Create tables if they don't exist."""
        with self._connect() as conn:
            conn.executescript(DB_SCHEMA)
        logger.info(f"SQLite database initialized at {self.db_path}")

    def _connect(self) -> sqlite3.Connection:
        """Create a connection with row factory."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent read performance
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    # ========================
    # Connections (Dashboard)
    # ========================

    def add_connection(self, id: str, name: str, connector_type: str, config: dict = {}) -> dict:
        """Register a new data source connection."""
        now = datetime.utcnow().isoformat()
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO connections (id, name, connector_type, config, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'disconnected', ?, ?)""",
                (id, name, connector_type, json.dumps(config), now, now),
            )
        return self.get_connection(id)

    def update_connection(self, id: str, **kwargs) -> dict:
        """Update connection fields."""
        allowed = {"name", "status", "last_sync", "item_count", "storage_bytes", "error_message", "config"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if "config" in updates and isinstance(updates["config"], dict):
            updates["config"] = json.dumps(updates["config"])
        updates["updated_at"] = datetime.utcnow().isoformat()

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [id]

        with self._connect() as conn:
            conn.execute(f"UPDATE connections SET {set_clause} WHERE id = ?", values)
        return self.get_connection(id)

    def get_connection(self, id: str) -> Optional[dict]:
        """Get a single connection by ID."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM connections WHERE id = ?", (id,)).fetchone()
        if row:
            d = dict(row)
            d["config"] = json.loads(d["config"])
            return d
        return None

    def list_connections(self) -> list[dict]:
        """List all connections."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM connections ORDER BY created_at DESC").fetchall()
        results = []
        for row in rows:
            d = dict(row)
            d["config"] = json.loads(d["config"])
            results.append(d)
        return results

    def delete_connection(self, id: str):
        """Delete a connection and all its associated data."""
        with self._connect() as conn:
            conn.execute("DELETE FROM file_index WHERE connection_id = ?", (id,))
            conn.execute("DELETE FROM contacts WHERE connection_id = ?", (id,))
            conn.execute("DELETE FROM calendar_events WHERE connection_id = ?", (id,))
            conn.execute("DELETE FROM transactions WHERE connection_id = ?", (id,))
            conn.execute("DELETE FROM connections WHERE id = ?", (id,))

    # ========================
    # File Index
    # ========================

    def add_file(self, **kwargs) -> dict:
        """Add a file to the index."""
        kwargs.setdefault("created_at", datetime.utcnow().isoformat())
        kwargs.setdefault("metadata", "{}")
        if isinstance(kwargs.get("metadata"), dict):
            kwargs["metadata"] = json.dumps(kwargs["metadata"])

        cols = ", ".join(kwargs.keys())
        placeholders = ", ".join("?" for _ in kwargs)
        with self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO file_index ({cols}) VALUES ({placeholders})", list(kwargs.values()))
        return kwargs

    def mark_file_indexed(self, file_id: str, indexed_in_faiss: bool = False, indexed_in_db: bool = False):
        """Mark a file as indexed in FAISS and/or structured DB."""
        updates = {}
        if indexed_in_faiss:
            updates["indexed_in_faiss"] = 1
        if indexed_in_db:
            updates["indexed_in_db"] = 1
        if not updates:
            return
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        with self._connect() as conn:
            conn.execute(f"UPDATE file_index SET {set_clause} WHERE id = ?", list(updates.values()) + [file_id])

    def get_rag_count(self, connection_id: str) -> int:
        """Get count of files indexed in FAISS for a connection."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as count FROM file_index WHERE connection_id = ? AND indexed_in_faiss = 1",
                (connection_id,),
            ).fetchone()
        return row["count"] if row else 0

    def list_files(self, connection_id: str = None) -> list[dict]:
        """List indexed files, optionally filtered by connection."""
        with self._connect() as conn:
            if connection_id:
                rows = conn.execute("SELECT * FROM file_index WHERE connection_id = ? ORDER BY file_name", (connection_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM file_index ORDER BY file_name").fetchall()
        return [dict(r) for r in rows]

    # ========================
    # Contacts
    # ========================

    def add_contact(self, **kwargs) -> dict:
        """Add or update a contact."""
        now = datetime.utcnow().isoformat()
        kwargs.setdefault("created_at", now)
        kwargs.setdefault("updated_at", now)
        kwargs.setdefault("metadata", "{}")
        if isinstance(kwargs.get("metadata"), dict):
            kwargs["metadata"] = json.dumps(kwargs["metadata"])

        cols = ", ".join(kwargs.keys())
        placeholders = ", ".join("?" for _ in kwargs)
        with self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO contacts ({cols}) VALUES ({placeholders})", list(kwargs.values()))
        return kwargs

    def search_contacts(self, query: str) -> list[dict]:
        """Search contacts by name, email, or phone."""
        pattern = f"%{query}%"
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM contacts
                   WHERE full_name LIKE ? OR email LIKE ? OR phone LIKE ? OR company LIKE ?
                   ORDER BY full_name""",
                (pattern, pattern, pattern, pattern),
            ).fetchall()
        return [dict(r) for r in rows]

    # ========================
    # Transactions
    # ========================

    def add_transaction(self, **kwargs) -> dict:
        """Add a financial transaction."""
        kwargs.setdefault("created_at", datetime.utcnow().isoformat())
        kwargs.setdefault("metadata", "{}")
        if isinstance(kwargs.get("metadata"), dict):
            kwargs["metadata"] = json.dumps(kwargs["metadata"])

        cols = ", ".join(kwargs.keys())
        placeholders = ", ".join("?" for _ in kwargs)
        with self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO transactions ({cols}) VALUES ({placeholders})", list(kwargs.values()))
        return kwargs

    def query_transactions(self, account: str = None, start_date: str = None, end_date: str = None) -> list[dict]:
        """Query transactions with optional filters."""
        conditions = []
        params = []
        if account:
            conditions.append("account_name = ?")
            params.append(account)
        if start_date:
            conditions.append("date >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("date <= ?")
            params.append(end_date)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as conn:
            rows = conn.execute(f"SELECT * FROM transactions {where} ORDER BY date DESC", params).fetchall()
        return [dict(r) for r in rows]

    def get_monthly_balances(self, account: str = None, year: int = None) -> list[dict]:
        """Get monthly ending balances for graphing."""
        conditions = []
        params = []
        if account:
            conditions.append("account_name = ?")
            params.append(account)
        if year:
            conditions.append("date LIKE ?")
            params.append(f"{year}-%")

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"""SELECT
                        strftime('%Y-%m', date) as month,
                        account_name,
                        SUM(CASE WHEN transaction_type = 'credit' THEN amount ELSE 0 END) as total_credits,
                        SUM(CASE WHEN transaction_type = 'debit' THEN amount ELSE 0 END) as total_debits,
                        SUM(CASE WHEN transaction_type = 'credit' THEN amount ELSE -amount END) as net
                    FROM transactions {where}
                    GROUP BY strftime('%Y-%m', date), account_name
                    ORDER BY month""",
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    # ========================
    # Calendar
    # ========================

    def add_event(self, **kwargs) -> dict:
        """Add a calendar event."""
        kwargs.setdefault("created_at", datetime.utcnow().isoformat())
        kwargs.setdefault("metadata", "{}")
        if isinstance(kwargs.get("metadata"), dict):
            kwargs["metadata"] = json.dumps(kwargs["metadata"])
        if isinstance(kwargs.get("attendees"), list):
            kwargs["attendees"] = json.dumps(kwargs["attendees"])

        cols = ", ".join(kwargs.keys())
        placeholders = ", ".join("?" for _ in kwargs)
        with self._connect() as conn:
            conn.execute(f"INSERT OR REPLACE INTO calendar_events ({cols}) VALUES ({placeholders})", list(kwargs.values()))
        return kwargs

    def query_events(self, start_date: str = None, end_date: str = None) -> list[dict]:
        """Query calendar events within a date range."""
        conditions = []
        params = []
        if start_date:
            conditions.append("start_time >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("start_time <= ?")
            params.append(end_date)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as conn:
            rows = conn.execute(f"SELECT * FROM calendar_events {where} ORDER BY start_time", params).fetchall()
        return [dict(r) for r in rows]

    # ========================
    # General query (for Agent)
    # ========================

    def execute_query(self, sql: str, params: tuple = ()) -> list[dict]:
        """Execute a read-only SQL query. Used by the Agent to answer structured data questions."""
        # Safety: only allow SELECT statements
        if not sql.strip().upper().startswith("SELECT"):
            raise ValueError("Only SELECT queries are allowed")
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def get_stats(self) -> dict:
        """Get database statistics for the dashboard."""
        with self._connect() as conn:
            stats = {
                "connections": conn.execute("SELECT COUNT(*) as count FROM connections").fetchone()["count"],
                "files": conn.execute("SELECT COUNT(*) as count FROM file_index").fetchone()["count"],
                "contacts": conn.execute("SELECT COUNT(*) as count FROM contacts").fetchone()["count"],
                "transactions": conn.execute("SELECT COUNT(*) as count FROM transactions").fetchone()["count"],
                "events": conn.execute("SELECT COUNT(*) as count FROM calendar_events").fetchone()["count"],
                "total_storage": conn.execute("SELECT COALESCE(SUM(size_bytes), 0) as total FROM file_index").fetchone()["total"],
            }
        return stats


# Singleton - initialized on startup
structured_db: Optional[StructuredDB] = None


def get_db() -> StructuredDB:
    """Get the structured database instance."""
    global structured_db
    if structured_db is None:
        from config import settings
        structured_db = StructuredDB(settings.data_path)
    return structured_db
