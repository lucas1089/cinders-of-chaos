"""Background job queue for Forge subprocess checks and future runners."""
from __future__ import annotations

import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class JobRecord:
    id: str
    kind: str
    label: str
    assignee: str = "local"
    status: str = "pending"  # pending | running | passed | failed | skipped | canceled
    started_at: float = 0.0
    ended_at: float = 0.0
    progress: int = 0
    steps: List[Dict[str, Any]] = field(default_factory=list)
    output: str = ""
    current_proc: Optional[subprocess.Popen[str]] = None
    cancel_requested: bool = False
    result: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        now = self.ended_at or time.time()
        elapsed = round(max(0.0, now - self.started_at), 2) if self.started_at else 0.0
        return {
            "id": self.id,
            "kind": self.kind,
            "label": self.label,
            "assignee": self.assignee,
            "status": self.status,
            "progress": self.progress,
            "elapsed": elapsed,
            "steps": list(self.steps),
            "output": self.output,
            "cancel_requested": self.cancel_requested,
            "result": self.result,
        }


class JobManager:
    def __init__(self, max_history: int = 30) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, JobRecord] = {}
        self._order: List[str] = []
        self._max_history = max_history

    def start(
        self,
        kind: str,
        label: str,
        runner: Callable[[JobRecord], None],
        assignee: str = "local",
    ) -> Dict[str, Any]:
        job_id = uuid.uuid4().hex[:10]
        rec = JobRecord(
            id=job_id,
            kind=kind,
            label=label,
            assignee=assignee,
            status="running",
            started_at=time.time(),
        )
        with self._lock:
            self._jobs[job_id] = rec
            self._order.append(job_id)
            while len(self._order) > self._max_history:
                old = self._order.pop(0)
                if self._jobs[old].status in ("running", "pending"):
                    self._order.insert(0, old)
                    break
                self._jobs.pop(old, None)

        def _wrap() -> None:
            try:
                runner(rec)
                with self._lock:
                    if rec.cancel_requested:
                        rec.status = "canceled"
                    elif rec.status == "running":
                        rec.status = "passed"
                    rec.progress = 100 if rec.status != "canceled" else rec.progress
            except Exception as exc:  # pragma: no cover - defensive
                with self._lock:
                    rec.status = "canceled" if rec.cancel_requested else "failed"
                    rec.output = (rec.output + "\n" + str(exc)).strip()
            finally:
                with self._lock:
                    rec.current_proc = None
                    rec.ended_at = time.time()

        t = threading.Thread(target=_wrap, name=f"forge-job-{job_id}", daemon=True)
        t.start()
        return rec.to_dict()

    def run_command(self, rec: JobRecord, cmd: List[str], cwd: str, timeout: int = 240) -> tuple[int, str]:
        with self._lock:
            if rec.cancel_requested:
                return -1, "Canceled"
            proc = subprocess.Popen(
                cmd,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            rec.current_proc = proc
        try:
            out, _ = proc.communicate(timeout=timeout)
            return proc.returncode, (out or "").strip()
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            return -2, ((out or "").strip() + f"\nTimed out after {timeout}s").strip()
        finally:
            with self._lock:
                rec.current_proc = None

    def cancel(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self._jobs.get(job_id)
            if not rec:
                return None
            rec.cancel_requested = True
            proc = rec.current_proc
            if proc is not None and proc.poll() is None:
                proc.terminate()
            if rec.status in ("running", "pending"):
                rec.status = "canceled"
            return rec.to_dict()

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self._jobs.get(job_id)
            return rec.to_dict() if rec else None

    def list(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [self._jobs[jid].to_dict() for jid in reversed(self._order) if jid in self._jobs]
