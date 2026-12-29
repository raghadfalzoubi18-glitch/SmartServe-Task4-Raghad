"""Persistent channel-neutral conversation storage; SQLite is for a single-worker demo."""
import json
import uuid
from database import get_connection

def init_conversations():
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            channel TEXT NOT NULL CHECK(channel IN ('web','telegram')),
            external_id TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'bot' CHECK(status IN ('bot','waiting_human','human','closed')),
            summary TEXT DEFAULT '',
            memory_summary TEXT DEFAULT '',
            summary_through INTEGER DEFAULT 0,
            assigned_to TEXT,
            reason TEXT,
            priority TEXT DEFAULT 'normal',
            agent_state TEXT DEFAULT '{}',
            failed_count INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(channel,external_id)
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL REFERENCES conversations(id),
            role TEXT NOT NULL CHECK(role IN ('user','assistant','staff','tool')),
            content TEXT NOT NULL,
            sources JSON DEFAULT '[]',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS messages_conversation ON messages(conversation_id,id);
        CREATE TABLE IF NOT EXISTS telegram_updates (update_id INTEGER PRIMARY KEY);
        """)

def resolve(channel, external_id):
    with get_connection() as conn:
        conn.execute("INSERT OR IGNORE INTO conversations(id,channel,external_id) VALUES(?,?,?)",
                     (str(uuid.uuid4()), channel, external_id))
        row = conn.execute("SELECT * FROM conversations WHERE channel=? AND external_id=?",(channel,external_id)).fetchone()
        return dict(row)

def get(cid):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM conversations WHERE id=?",(cid,)).fetchone()
        return dict(row) if row else None

def update(cid, **fields):
    allowed = {"status","summary","memory_summary","summary_through","assigned_to","reason","priority","agent_state","failed_count"}
    if not fields or not set(fields) <= allowed:
        raise ValueError("Invalid field")
    with get_connection() as conn:
        conn.execute("UPDATE conversations SET "+", ".join(k+"=?" for k in fields)+", updated_at=CURRENT_TIMESTAMP WHERE id=?", (*fields.values(),cid))

def add(cid, role, content, sources=None):
    with get_connection() as conn:
        cur=conn.execute("INSERT INTO messages(conversation_id,role,content,sources) VALUES(?,?,?,?)",(cid,role,content,json.dumps(sources or [],ensure_ascii=False)))
        conn.execute("UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",(cid,))
        return cur.lastrowid

def messages(cid):
    with get_connection() as conn:
        rows=conn.execute("SELECT id,role,content,sources,created_at FROM messages WHERE conversation_id=? ORDER BY id",(cid,)).fetchall()
    return [dict(r)|{"sources":json.loads(r["sources"])} for r in rows]

def recent_count(cid):
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) FROM messages WHERE conversation_id=? AND role='user' AND created_at > datetime('now','-60 seconds')",(cid,)).fetchone()[0]

def list_all():
    with get_connection() as conn:
        rows=conn.execute("""SELECT id, channel,status,summary,priority,assigned_to,updated_at,
           (SELECT content FROM messages WHERE conversation_id=c.id ORDER BY id DESC LIMIT 1) last_message
           FROM conversations c ORDER BY CASE WHEN status='waiting_human' THEN 0 ELSE 1 END,
           CASE WHEN priority='high' THEN 0 ELSE 1 END,updated_at DESC""").fetchall()
    return [dict(r) for r in rows]

def public_view(c):
    return {"id":c["id"],"status":c["status"],"messages":messages(c["id"])}

def staff_view(c):
    return {k:v for k,v in c.items() if k not in {"agent_state","memory_summary","summary_through","failed_count"}}|{"messages":messages(c["id"])}

def seen_update(update_id):
    with get_connection() as conn:
        return conn.execute("SELECT 1 FROM telegram_updates WHERE update_id=?",(update_id,)).fetchone() is not None

def mark_update(update_id):
    with get_connection() as conn:
        conn.execute("INSERT OR IGNORE INTO telegram_updates VALUES(?)",(update_id,))
