"""Profile numbers of buyers: FunPay opens a profile by its number only, a nickname answers 404.

Orders, chats and messages carry both, so every page the bot reads anyway fills this in.
"""
from __future__ import annotations

from threading import Lock

_MAX_KNOWN = 20_000
_ids: dict[str, int] = {}
_lock = Lock()


def remember(username: object, user_id: object) -> None:
    name = str(username or "").strip()
    try:
        number = int(str(user_id))
    except ValueError:
        return
    if not name or number <= 0:
        return
    with _lock:
        _ids.pop(name, None)
        _ids[name] = number
        while len(_ids) > _MAX_KNOWN:
            del _ids[next(iter(_ids))]


def known_id(username: str) -> int | None:
    return _ids.get((username or "").strip())
