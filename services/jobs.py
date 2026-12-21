"""
Background jobs for the admin operations (scraping the OBI site, downloading
answers...), which can take several minutes.

Starting a job returns right away; the work runs in a thread and its state
(progress, result or error) is read later by id. Only one job runs at a time,
because every operation rewrites ``questions/answer_urls.json``.

Plain Python on purpose (no web framework), so it works the same with Flask
or FastAPI. The state lives in the memory of the process: run the server
with a single process (e.g. ``gunicorn --workers 1 --threads 4``) and keep in
mind that a restart forgets the jobs (finished work is already saved).
"""
import threading
import traceback
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Callable

RUNNING = "running"
DONE = "done"
FAILED = "failed"

MAX_FINISHED_JOBS = 20

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

class JobAlreadyRunning(Exception):
    def __init__(self, job: "Job"):
        super().__init__(f"Job {job.id} ({job.kind}) is still running")
        self.job = job

class Job:
    def __init__(self, kind: str, params: dict):
        self.id = uuid.uuid4().hex
        self.kind = kind
        self.params = params
        self.status = RUNNING
        self.progress = {"stage": "Iniciando", "current": None, "total": None}
        self.result = None
        self.error = None
        self.started_at = _now()
        self.finished_at = None
        self._lock = threading.Lock()

    def report(self, stage: str | None = None, current: int | None = None, total: int | None = None):
        """Progress callback given to the operation: report("Baixando gabaritos", 3, 40)."""
        with self._lock:
            if stage is not None:
                self.progress = {"stage": stage, "current": current, "total": total}
            else:
                self.progress = {**self.progress, "current": current, "total": total}

    def _finish(self, status: str, result=None, error: str | None = None):
        with self._lock:
            self.status = status
            self.result = result
            self.error = error
            self.finished_at = _now()

    def to_dict(self) -> dict:
        with self._lock:
            return {
                "id": self.id,
                "kind": self.kind,
                "params": self.params,
                "status": self.status,
                "progress": dict(self.progress),
                "result": self.result,
                "error": self.error,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }

class JobManager:
    def __init__(self, on_finish: Callable[[Job], None] | None = None):
        self._lock = threading.Lock()
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        self._running: Job | None = None
        self._on_finish = on_finish

    def start(self, kind: str, params: dict, func: Callable[[Callable], dict]) -> Job:
        """
        Runs ``func(report)`` in a background thread and returns its job.
        ``func`` returns the result (a JSON-serializable dict); any exception
        ends the job as failed with ``str(exception)`` as the error.

        :raises JobAlreadyRunning: when another job has not finished yet
        """
        with self._lock:
            if self._running is not None:
                raise JobAlreadyRunning(self._running)

            job = Job(kind, params)
            self._running = job
            self._jobs[job.id] = job
            self._forget_old()

        thread = threading.Thread(target=self._run, args=(job, func), name=f"job-{kind}", daemon=True)
        thread.start()
        return job

    def _run(self, job: Job, func: Callable[[Callable], dict]):
        try:
            result = func(job.report)
            job._finish(DONE, result=result)
        except Exception as e:
            traceback.print_exc()
            job._finish(FAILED, error=str(e) or e.__class__.__name__)
        finally:
            with self._lock:
                self._running = None
            if self._on_finish is not None:
                try:
                    self._on_finish(job)
                except Exception:
                    traceback.print_exc()

    def _forget_old(self):
        # keeps the running job and the last finished ones
        finished = [job_id for job_id, job in self._jobs.items() if job.status != RUNNING]
        for job_id in finished[: max(0, len(finished) - MAX_FINISHED_JOBS)]:
            del self._jobs[job_id]

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def current(self) -> Job | None:
        """The running job, or else the last one started (None if there was none)."""
        with self._lock:
            if self._running is not None:
                return self._running
            return next(reversed(self._jobs.values()), None)
