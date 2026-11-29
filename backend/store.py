from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4


def now():
    return datetime.now(timezone.utc).isoformat()


class MissingConversation(Exception):
    pass


class ConversationBusy(Exception):
    pass


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            with sqlite3.connect(path) as source:
                columns = {row[1] for row in source.execute("PRAGMA table_info(conversations)")}
                if columns and "owner_id" not in columns:
                    backup_dir = path.parent / "backups"
                    backup_dir.mkdir(exist_ok=True)
                    destination = sqlite3.connect(backup_dir / f"before-accounts-{uuid4().hex}.sqlite3")
                    try:
                        source.backup(destination)
                    finally:
                        destination.close()
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    request_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL DEFAULT '',
                    image TEXT,
                    status TEXT NOT NULL CHECK(status IN ('completed', 'streaming', 'stopped', 'error')),
                    error TEXT,
                    metrics TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation_id, created_at);
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(conversations)")}
            for name, definition in {"provider": "TEXT NOT NULL DEFAULT 'local'", "route_key": "TEXT", "model_id": "TEXT", "owner_id": "TEXT NOT NULL DEFAULT 'legacy'"}.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE conversations ADD COLUMN {name} {definition}")
            db.execute("UPDATE messages SET status='stopped' WHERE status='streaming'")
            db.execute("CREATE INDEX IF NOT EXISTS conversations_owner ON conversations(owner_id, updated_at)")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def message(row):
        value = dict(row)
        value["metrics"] = json.loads(value["metrics"]) if value["metrics"] else None
        value["image_url"] = f"/api/images/{value['image']}" if value["image"] else None
        return value

    def assign_legacy(self, owner_id):
        with self.connection() as db:
            db.execute("UPDATE conversations SET owner_id=? WHERE owner_id='legacy'", (owner_id,))

    def owns_image(self, name, owner_id):
        with self.connection() as db:
            return db.execute("SELECT 1 FROM messages m JOIN conversations c ON c.id=m.conversation_id WHERE m.image=? AND c.owner_id=?", (name, owner_id)).fetchone() is not None

    def list(self, owner_id="legacy"):
        with self.connection() as db:
            rows = db.execute("""
                SELECT c.*,
                    (SELECT COUNT(*) FROM messages m WHERE m.conversation_id=c.id AND m.role='user') AS message_count,
                    (SELECT content FROM messages m WHERE m.conversation_id=c.id AND m.role='user' ORDER BY rowid DESC LIMIT 1) AS preview
                FROM conversations c WHERE owner_id=? ORDER BY updated_at DESC LIMIT 500
            """, (owner_id,)).fetchall()
        return [dict(row) for row in rows]

    def create(self, provider="local", route_key=None, model_id=None, owner_id="legacy"):
        item = {"id": uuid4().hex, "title": "新的对话", "created_at": now(), "updated_at": now(),
                "provider": provider, "route_key": route_key, "model_id": model_id, "owner_id": owner_id}
        with self.connection() as db:
            db.execute("INSERT INTO conversations (id,title,created_at,updated_at,provider,route_key,model_id,owner_id) VALUES (:id,:title,:created_at,:updated_at,:provider,:route_key,:model_id,:owner_id)", item)
        return {**item, "message_count": 0, "preview": ""}

    def get(self, conversation_id, owner_id=None):
        with self.connection() as db:
            row = db.execute("SELECT * FROM conversations WHERE id=?", (conversation_id,)).fetchone()
            if row is None or (owner_id is not None and row["owner_id"] != owner_id):
                raise MissingConversation()
            messages = db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY rowid", (conversation_id,)).fetchall()
        return {**dict(row), "messages": [self.message(message) for message in messages]}

    def rename(self, conversation_id, title):
        with self.connection() as db:
            result = db.execute("UPDATE conversations SET title=?, updated_at=? WHERE id=?", (title, now(), conversation_id))
            if not result.rowcount:
                raise MissingConversation()

    def delete(self, conversation_id):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require_idle(db, conversation_id)
            images = [row[0] for row in db.execute("SELECT image FROM messages WHERE conversation_id=? AND image IS NOT NULL", (conversation_id,))]
            if not db.execute("DELETE FROM conversations WHERE id=?", (conversation_id,)).rowcount:
                raise MissingConversation()
        return images

    @staticmethod
    def require_idle(db, conversation_id):
        if db.execute("SELECT 1 FROM messages WHERE conversation_id=? AND status='streaming' LIMIT 1", (conversation_id,)).fetchone():
            raise ConversationBusy()

    def prepare(self, conversation_id, content, image=None):
        request_id = uuid4().hex
        stamp = now()
        user_id, assistant_id = uuid4().hex, uuid4().hex
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM conversations WHERE id=?", (conversation_id,)).fetchone():
                raise MissingConversation()
            self.require_idle(db, conversation_id)
            count = db.execute("SELECT COUNT(*) FROM messages WHERE conversation_id=?", (conversation_id,)).fetchone()[0]
            title = (content.strip().replace("\n", " ")[:36] or "图片问答") if count == 0 else None
            for message_id, role, text, picture, status in [
                (user_id, "user", content, image, "completed"),
                (assistant_id, "assistant", "", None, "streaming"),
            ]:
                db.execute("""INSERT INTO messages
                    (id, conversation_id, request_id, role, content, image, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (message_id, conversation_id, request_id, role, text, picture, status, stamp))
            if title:
                db.execute("UPDATE conversations SET title=?, updated_at=? WHERE id=?", (title, stamp, conversation_id))
            else:
                db.execute("UPDATE conversations SET updated_at=? WHERE id=?", (stamp, conversation_id))
        conversation = self.get(conversation_id)
        return conversation, user_id, assistant_id

    def checkpoint(self, message_id, content):
        with self.connection() as db:
            db.execute("UPDATE messages SET content=? WHERE id=? AND status='streaming'", (content, message_id))

    def interrupt(self, message_id):
        with self.connection() as db:
            db.execute("UPDATE messages SET status='stopped' WHERE id=? AND status='streaming'", (message_id,))

    def finish(self, message_id, content, status, error=None, metrics=None):
        with self.connection() as db:
            db.execute("UPDATE messages SET content=?, status=?, error=?, metrics=? WHERE id=?", (
                content, status, error, json.dumps(metrics) if metrics else None, message_id,
            ))
        with self.connection() as db:
            row = db.execute("SELECT * FROM messages WHERE id=?", (message_id,)).fetchone()
        return self.message(row)
