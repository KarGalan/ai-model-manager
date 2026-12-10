
import sqlite3

from contextlib import contextmanager

from . import ROOT_DIR


DB_PATH = ROOT_DIR / "data" / "app.db"


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def init_db():
    with get_connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (chat_id)
                    REFERENCES chats(id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_messages_chat
                ON messages(chat_id, id);

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
        """)


def save_turn(chat_id, model_id, prompt, answer):
    with get_connection() as db:
        if chat_id is None:
            title = prompt.replace("\n", " ")[:60]

            cursor = db.execute(
                """
                INSERT INTO chats (model_id, title)
                VALUES (?, ?)
                """,
                (model_id, title or "New chat")
            )

            chat_id = cursor.lastrowid

        else:
            chat = db.execute(
                "SELECT model_id FROM chats WHERE id = ?",
                (chat_id,)
            ).fetchone()

            if chat is None or chat["model_id"] != model_id:
                raise ValueError("Invalid chat or model ID")

        db.executemany(
            """
            INSERT INTO messages (chat_id, role, content)
            VALUES (?, ?, ?)
            """,
            [
                (chat_id, "user", prompt),
                (chat_id, "assistant", answer)
            ]
        )

    return chat_id


def list_chats():
    with get_connection() as db:
        rows = db.execute(
            """
            SELECT id, model_id, title, created_at
            FROM chats
            ORDER BY id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def get_chat(chat_id):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM chats WHERE id = ?",
            (chat_id,)
        ).fetchone()

        return dict(row) if row else None


def get_chat_messages(chat_id, limit=6):
    with get_connection() as db:
        rows = db.execute(
            """
            SELECT role, content
            FROM messages
            WHERE chat_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (chat_id, limit)
        ).fetchall()

        return [dict(row) for row in reversed(rows)]


def get_setting(key, default=None):
    with get_connection() as db:
        row = db.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (key,)
        ).fetchone()

        return row["value"] if row else default


def set_setting(key, value):
    with get_connection() as db:
        db.execute(
            """
            INSERT INTO app_settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key)
            DO UPDATE SET value = excluded.value
            """,
            (key, str(value))
        )
