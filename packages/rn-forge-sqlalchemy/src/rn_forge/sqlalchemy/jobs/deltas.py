"""Changes to the ``job`` table as a stream an application can merge."""

import asyncio
from collections.abc import AsyncIterator

from rn_forge.sqlalchemy.jobs.models import TERMINAL, Job, JobSnapshot, JobState
from rn_forge.sqlalchemy.logging import quiet_sql
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

__all__ = ["job_deltas"]

_Seen = tuple[JobState, int, str | None]


async def job_deltas(
    sessions: async_sessionmaker[AsyncSession], *, interval: float = 0.5
) -> AsyncIterator[list[JobSnapshot]]:
    """Yield the jobs that changed, once per tick.

    The first list holds every job that is not in a terminal state. Each later
    list, produced ``interval`` seconds after the previous one, holds the jobs
    that are new or whose state, progress or progress note changed since the
    last tick, terminal ones included. Both are ordered by creation time, then
    id. A tick with no change yields ``[]``. Jobs removed from the table are
    forgotten, so a job re-inserted under the same id is yielded again.

    Each tick opens and closes its own session; none is held across a yield.

    Args:
        sessions: Opens a session per tick.
        interval: Seconds between ticks.

    Yields:
        The snapshots to send for one tick.

    Raises:
        ValueError: ``interval`` is not positive; raised when the generator is
            first advanced.
    """
    if interval <= 0:
        raise ValueError(f"interval must be positive, got {interval}")
    seen: dict[str, _Seen] = {}
    first = True
    while True:
        if not first:
            await asyncio.sleep(interval)
        async with sessions() as session:
            with quiet_sql():
                result = await session.scalars(
                    select(Job).order_by(Job.created_at, Job.id)
                )
            snapshots = [JobSnapshot.from_job(job) for job in result]
        current = {s.id: (s.state, s.progress, s.progress_note) for s in snapshots}
        if first:
            changed = [s for s in snapshots if s.state not in TERMINAL]
        else:
            changed = [s for s in snapshots if seen.get(s.id) != current[s.id]]
        seen = current
        first = False
        yield changed
