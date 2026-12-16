import json
import sqlite3
from .engine import VerificationJob, Status


class JobStore:
    def __init__(self, path: str = "nexus_verify.db"):
        self.path = path
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    revision TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
            """)

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def save(self, job: VerificationJob) -> None:
        payload = {
            "acceptance_criteria": job.acceptance_criteria,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "evidence": job.evidence,
            "history": job.history,
        }
        with self._connect() as db:
            db.execute("""
                INSERT INTO jobs(id, task_id, revision, status, payload)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    revision=excluded.revision,
                    status=excluded.status,
                    payload=excluded.payload
            """, (job.id, job.task_id, job.revision, job.status.value, json.dumps(payload)))

    def get(self, job_id: str) -> VerificationJob | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        data = json.loads(row["payload"])
        job = VerificationJob(
            task_id=row["task_id"],
            revision=row["revision"],
            acceptance_criteria=data["acceptance_criteria"],
            id=row["id"],
        )
        job.status = Status(row["status"])
        job.created_at = data["created_at"]
        job.updated_at = data["updated_at"]
        job.evidence = data["evidence"]
        job.history = data["history"]
        return job

    def list(self) -> list[VerificationJob]:
        with self._connect() as db:
            rows = db.execute("SELECT id FROM jobs ORDER BY rowid DESC").fetchall()
        return [self.get(row["id"]) for row in rows]
