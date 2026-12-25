import sqlite3
import json
import datetime
from contextlib import contextmanager
from pathlib import Path
from typing import List, Dict, Any, Optional
from config import DB_PATH

class MemoryDatabase:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = str(db_path)
        self.init_db()

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Sessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            # Messages table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_calls TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(session_id) REFERENCES sessions(id)
                )
            ''')
            # Persistent Knowledge / Facts Memory
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS knowledge_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(category, key)
                )
            ''')
            # Tool & Action Audit Log
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    action_type TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    inputs TEXT,
                    output TEXT,
                    status TEXT NOT NULL,
                    duration_ms REAL
                )
            ''')
            # Key-Value Settings / State
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS system_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            ''')
            # Persistent Task State (for multi-step autonomous continuation)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS task_state (
                    task_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'in_progress',
                    step_index INTEGER DEFAULT 0,
                    max_steps INTEGER DEFAULT 8,
                    plan_json TEXT,
                    history_json TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            # Consequential Action Approvals
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS pending_approvals (
                    id TEXT PRIMARY KEY,
                    task_id TEXT,
                    action_type TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    parameters_json TEXT NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    resolved_at TIMESTAMP
                )
            ''')
            # User-managed learning and certification tracker. Pricing fields are
            # evidence labels, not booleans: unknown stays unknown until verified.
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS learning_courses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_name TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    issuer_status TEXT NOT NULL DEFAULT 'not_verified',
                    official_url TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'Other IT subjects',
                    difficulty TEXT NOT NULL DEFAULT 'Not stated',
                    estimated_duration TEXT NOT NULL DEFAULT 'Not stated',
                    learning_free TEXT NOT NULL DEFAULT 'not_verified',
                    enrollment_free TEXT NOT NULL DEFAULT 'not_verified',
                    assessment_free TEXT NOT NULL DEFAULT 'not_verified',
                    certificate_type TEXT NOT NULL DEFAULT 'Not verified',
                    certificate_cost TEXT NOT NULL DEFAULT 'not_verified',
                    verification_url TEXT NOT NULL DEFAULT '',
                    progress_percent INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'planned',
                    assessment_status TEXT NOT NULL DEFAULT 'not_started',
                    certificate_available INTEGER NOT NULL DEFAULT 0,
                    completion_date TEXT NOT NULL DEFAULT '',
                    certificate_path TEXT NOT NULL DEFAULT '',
                    source_evidence TEXT NOT NULL DEFAULT '[]',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            course_columns = {row[1] for row in cursor.execute("PRAGMA table_info(learning_courses)").fetchall()}
            if "issuer_status" not in course_columns:
                cursor.execute("ALTER TABLE learning_courses ADD COLUMN issuer_status TEXT NOT NULL DEFAULT 'not_verified'")
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS learning_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_id INTEGER,
                    activity_type TEXT NOT NULL,
                    source_title TEXT NOT NULL DEFAULT '',
                    source_url TEXT NOT NULL DEFAULT '',
                    question TEXT NOT NULL DEFAULT '',
                    learner_answer TEXT NOT NULL DEFAULT '',
                    response TEXT NOT NULL DEFAULT '',
                    assessment_mode TEXT NOT NULL DEFAULT 'practice',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(course_id) REFERENCES learning_courses(id)
                )
            ''')
            conn.commit()

    # Session & Chat History Methods
    def create_session(self, session_id: str, title: str = "New Session"):
        with self.get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO sessions (id, title) VALUES (?, ?)",
                (session_id, title)
            )
            conn.commit()

    def get_sessions(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def add_message(self, session_id: str, role: str, content: str, tool_calls: Optional[List[Dict[str, Any]]] = None):
        self.create_session(session_id)
        with self.get_connection() as conn:
            tc_json = json.dumps(tool_calls) if tool_calls else None
            conn.execute(
                "INSERT INTO messages (session_id, role, content, tool_calls) VALUES (?, ?, ?, ?)",
                (session_id, role, content, tc_json)
            )
            conn.execute(
                "UPDATE sessions SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (session_id,)
            )
            conn.commit()

    def get_messages(self, session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC LIMIT ?",
                (session_id, limit)
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                if d.get("tool_calls"):
                    try:
                        d["tool_calls"] = json.loads(d["tool_calls"])
                    except Exception:
                        pass
                result.append(d)
            return result

    # Knowledge Memory Methods
    def store_fact(self, category: str, key: str, value: str, confidence: float = 1.0):
        with self.get_connection() as conn:
            conn.execute('''
                INSERT INTO knowledge_memory (category, key, value, confidence, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(category, key) DO UPDATE SET
                    value = excluded.value,
                    confidence = excluded.confidence,
                    updated_at = CURRENT_TIMESTAMP
            ''', (category, key, value, confidence))
            conn.commit()

    def get_all_facts(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM knowledge_memory ORDER BY category, key").fetchall()
            return [dict(r) for r in rows]

    def delete_fact(self, fact_id: int):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM knowledge_memory WHERE id = ?", (fact_id,))
            conn.commit()

    # Audit Logs
    def log_action(self, action_type: str, tool_name: str, inputs: Any, output: Any, status: str, duration_ms: float = 0.0):
        with self.get_connection() as conn:
            in_str = json.dumps(inputs) if not isinstance(inputs, str) else inputs
            out_str = json.dumps(output) if not isinstance(output, str) else output
            # Truncate output log to avoid huge DB records
            if len(out_str) > 5000:
                out_str = out_str[:5000] + "... [truncated]"
            conn.execute(
                "INSERT INTO audit_logs (action_type, tool_name, inputs, output, status, duration_ms) VALUES (?, ?, ?, ?, ?, ?)",
                (action_type, tool_name, in_str, out_str, status, duration_ms)
            )
            conn.commit()

    def get_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]

    # Task State Management Methods
    def save_task_state(
        self,
        task_id: str,
        session_id: str,
        objective: str,
        status: str = "in_progress",
        step_index: int = 0,
        max_steps: int = 8,
        plan: Optional[List[str]] = None,
        history: Optional[List[Dict[str, Any]]] = None
    ):
        with self.get_connection() as conn:
            plan_str = json.dumps(plan) if plan else None
            hist_str = json.dumps(history) if history else None
            conn.execute('''
                INSERT INTO task_state (task_id, session_id, objective, status, step_index, max_steps, plan_json, history_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(task_id) DO UPDATE SET
                    status = excluded.status,
                    step_index = excluded.step_index,
                    plan_json = excluded.plan_json,
                    history_json = excluded.history_json,
                    updated_at = CURRENT_TIMESTAMP
            ''', (task_id, session_id, objective, status, step_index, max_steps, plan_str, hist_str))
            conn.commit()

    def get_task_state(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM task_state WHERE task_id = ?", (task_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            if d.get("plan_json"):
                try:
                    d["plan"] = json.loads(d["plan_json"])
                except Exception:
                    d["plan"] = []
            if d.get("history_json"):
                try:
                    d["history"] = json.loads(d["history_json"])
                except Exception:
                    d["history"] = []
            return d

    def list_active_tasks(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM task_state WHERE status = 'in_progress' ORDER BY updated_at DESC").fetchall()
            result = []
            for r in rows:
                d = dict(r)
                if d.get("plan_json"):
                    try:
                        d["plan"] = json.loads(d["plan_json"])
                    except Exception:
                        d["plan"] = []
                result.append(d)
            return result

    # Consequential Action Approvals
    def create_pending_approval(self, approval_id: str, task_id: str, action_type: str, tool_name: str, description: str, parameters: Dict[str, Any]):
        with self.get_connection() as conn:
            conn.execute('''
                INSERT INTO pending_approvals (id, task_id, action_type, tool_name, description, parameters_json, status)
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
            ''', (approval_id, task_id, action_type, tool_name, description, json.dumps(parameters)))
            conn.commit()

    def resolve_approval(self, approval_id: str, approved: bool) -> bool:
        new_status = "approved" if approved else "rejected"
        with self.get_connection() as conn:
            cur = conn.execute('''
                UPDATE pending_approvals
                SET status = ?, resolved_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'pending'
            ''', (new_status, approval_id))
            conn.commit()
            return cur.rowcount > 0

    def get_pending_approvals(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM pending_approvals WHERE status = 'pending' ORDER BY created_at ASC").fetchall()
            res = []
            for r in rows:
                d = dict(r)
                if d.get("parameters_json"):
                    try:
                        d["parameters"] = json.loads(d["parameters_json"])
                    except Exception:
                        d["parameters"] = {}
                res.append(d)
            return res

    # Course and certification tracking
    def create_learning_course(self, fields: Dict[str, Any]) -> Dict[str, Any]:
        columns = (
            "course_name", "provider", "issuer_status", "official_url", "category", "difficulty",
            "estimated_duration", "learning_free", "enrollment_free", "assessment_free",
            "certificate_type", "certificate_cost", "verification_url", "progress_percent",
            "status", "assessment_status", "certificate_available", "completion_date",
            "certificate_path", "source_evidence", "notes",
        )
        values = [fields.get(name, "") for name in columns]
        with self.get_connection() as conn:
            cur = conn.execute(
                f"INSERT INTO learning_courses ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
                values,
            )
            conn.commit()
            return self.get_learning_course(int(cur.lastrowid)) or {}

    def get_learning_course(self, course_id: int) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM learning_courses WHERE id = ?", (course_id,)).fetchone()
            return dict(row) if row else None

    def list_learning_courses(self, category: str = "", status: str = "") -> List[Dict[str, Any]]:
        clauses, values = [], []
        if category:
            clauses.append("category = ?")
            values.append(category)
        if status:
            clauses.append("status = ?")
            values.append(status)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.get_connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM learning_courses{where} ORDER BY updated_at DESC, id DESC", values
            ).fetchall()
            return [dict(row) for row in rows]

    def update_learning_course(self, course_id: int, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        allowed = {
            "course_name", "provider", "issuer_status", "official_url", "category", "difficulty", "estimated_duration",
            "learning_free", "enrollment_free", "assessment_free", "certificate_type", "certificate_cost",
            "verification_url", "progress_percent", "status", "assessment_status", "certificate_available",
            "completion_date", "certificate_path", "source_evidence", "notes",
        }
        patch = {key: value for key, value in fields.items() if key in allowed}
        if not patch:
            return self.get_learning_course(course_id)
        assignments = ", ".join(f"{key} = ?" for key in patch)
        with self.get_connection() as conn:
            conn.execute(
                f"UPDATE learning_courses SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                [*patch.values(), course_id],
            )
            conn.commit()
        return self.get_learning_course(course_id)

    def add_learning_record(self, fields: Dict[str, Any]) -> Dict[str, Any]:
        names = (
            "course_id", "activity_type", "source_title", "source_url", "question",
            "learner_answer", "response", "assessment_mode",
        )
        with self.get_connection() as conn:
            cur = conn.execute(
                f"INSERT INTO learning_records ({', '.join(names)}) VALUES ({', '.join('?' for _ in names)})",
                [fields.get(name, "") for name in names],
            )
            row = conn.execute("SELECT * FROM learning_records WHERE id = ?", (cur.lastrowid,)).fetchone()
            conn.commit()
            return dict(row) if row else {}

    def list_learning_records(self, course_id: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            if course_id is None:
                rows = conn.execute(
                    "SELECT * FROM learning_records ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM learning_records WHERE course_id = ? ORDER BY id DESC LIMIT ?",
                    (course_id, limit),
                ).fetchall()
            return [dict(row) for row in rows]

# Global database instance
db = MemoryDatabase()
