"""Active orders of an account, kept for two minutes and shared by every screen that shows them."""
from __future__ import annotations

import asyncio
import logging
import time

from services.statistics_service import StatisticsService

logger = logging.getLogger("services.active_orders")

TTL_SECONDS = 120.0

_loaded: dict[int, tuple[float, object, dict]] = {}
_loading: dict[int, asyncio.Task] = {}
_latest: dict[int, tuple[float, object, dict]] = {}
_renewing: set[asyncio.Task] = set()


def cached(account_id: int) -> dict | None:
    entry = _loaded.get(account_id)
    if entry is None or entry[1] is not StatisticsService.get_active_orders:
        return None
    return entry[2] if time.monotonic() - entry[0] < TTL_SECONDS else None


def forget(account_id: int) -> None:
    _loaded.pop(account_id, None)
    _latest.pop(account_id, None)
    _loading.pop(account_id, None)


async def latest(account) -> dict:
    """For a counter in a menu: the last answer at once, also an old or a failed one.

    It waits only the first time. An answer older than two minutes is renewed in the background.
    """
    entry = _latest.get(account.id)
    if entry is None or entry[1] is not StatisticsService.get_active_orders:
        return await load(account)
    if time.monotonic() - entry[0] >= TTL_SECONDS:
        task = asyncio.create_task(load(account))
        _renewing.add(task)
        task.add_done_callback(_renewed)
    return entry[2]


def has_latest(account_id: int) -> bool:
    return account_id in _latest


def _renewed(task: asyncio.Task) -> None:
    _renewing.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.debug("active orders were not renewed: %s", type(task.exception()).__name__)


async def load(account, *, fresh: bool = False) -> dict:
    """The orders as StatisticsService returns them; a failed answer is not kept."""
    if not fresh and (data := cached(account.id)) is not None:
        return data
    task = _loading.get(account.id)
    if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
        task = _loading[account.id] = asyncio.create_task(_load(account))
    return await asyncio.shield(task)


async def _load(account) -> dict:
    provider = StatisticsService.get_active_orders
    try:
        data = await asyncio.to_thread(provider, account)
        # After a refund the answer that was already on its way is out of date.
        if _loading.get(account.id) is asyncio.current_task():
            entry = (time.monotonic(), provider, data)
            _latest[account.id] = entry
            if data.get("success"):
                _loaded[account.id] = entry
        return data
    finally:
        if _loading.get(account.id) is asyncio.current_task():
            _loading.pop(account.id, None)
