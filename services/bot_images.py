"""Номера картинок, которые отправил бот.

Невидимый знак бота есть только в тексте, к картинке его не добавить. Номера сообщений на FunPay не повторяются,
поэтому по ним картинка бота отличается от картинки продавца и после перезапуска.
"""
from __future__ import annotations

import logging
import threading
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)

KEEP_DAYS = 90
_RECENT = 2000
_recent: OrderedDict[int, None] = OrderedDict()
_lock = threading.Lock()
_cleaned_on: list = [None]


def _keep(message_id: int) -> None:
    with _lock:
        _recent[message_id] = None
        while len(_recent) > _RECENT:
            _recent.popitem(last=False)


def remember(message_id: int) -> None:
    """Ошибка базы не мешает отправке: до перезапуска номер всё равно известен."""
    message_id = int(message_id)
    _keep(message_id)
    from database.models import BotImage
    from database.session import get_session_sync

    now = datetime.now(timezone.utc)
    try:
        with get_session_sync() as session:
            if _cleaned_on[0] != now.date():
                session.query(BotImage).filter(BotImage.sent_at < now - timedelta(days=KEEP_DAYS)).delete()
                session.commit()
                _cleaned_on[0] = now.date()
            session.add(BotImage(message_id=message_id, sent_at=now))
            session.commit()
    except IntegrityError:
        pass
    except Exception as error:  # noqa: BLE001
        logger.warning("Номер картинки бота не сохранён: %s", type(error).__name__)


def known(message_ids) -> set[int]:
    """Какие из этих сообщений — картинки бота."""
    ids = {int(message_id) for message_id in message_ids}
    with _lock:
        found = {message_id for message_id in ids if message_id in _recent}
    rest = ids - found
    if not rest:
        return found
    from database.models import BotImage
    from database.session import get_session_sync

    try:
        with get_session_sync() as session:
            found |= {row[0] for row in session.query(BotImage.message_id).filter(BotImage.message_id.in_(rest))}
    except Exception as error:  # noqa: BLE001
        logger.warning("Картинки бота не проверены: %s", type(error).__name__)
    return found
