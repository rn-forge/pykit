"""Durable jobs stored in the application's own database.

Importing this subpackage adds the ``job`` and ``job_log`` tables to
:attr:`rn_forge.sqlalchemy.Base.metadata`; the application's migration creates
them.

Provides:
    Job, JobLog, JobState, JobSnapshot: The tables, their states and a frozen
        view of a job.
    job_deltas: Yields the jobs that changed, once per tick, for an event stream.
    JobWorker: Claims pending jobs and runs them through a commons ``JobRunner``.
    JobContext: What a handler uses to report progress, log and check for cancel.
    Handler: A job handler: a coroutine function taking a :class:`JobContext`.
    WorkerStatus: Whether the worker is running, paused or holding jobs.
    JobCancelled: Raised by :meth:`JobContext.checkpoint`.
"""

from rn_forge.commons.runtime.jobs import JobCancelled
from rn_forge.sqlalchemy.jobs.deltas import job_deltas
from rn_forge.sqlalchemy.jobs.models import Job, JobLog, JobSnapshot, JobState
from rn_forge.sqlalchemy.jobs.worker import Handler, JobContext, JobWorker, WorkerStatus

__all__ = [
    "Handler",
    "Job",
    "JobCancelled",
    "JobContext",
    "JobLog",
    "JobSnapshot",
    "JobState",
    "JobWorker",
    "WorkerStatus",
    "job_deltas",
]
