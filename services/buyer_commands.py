"""Commands a buyer sends to the FunPay chat: one form for the whole bot, always with one «!»."""

from __future__ import annotations

import asyncio
import re

_ORDER_ONLY = re.compile(r"[#№]\s*[A-Za-z0-9]{6,12}|(?=[A-Za-z]*\d)[A-Za-z0-9]{8}")
_TAIL = ".!?,;: \t\n"


def normalize_buyer_command(value: str | None) -> str:
    return " ".join((value or "").casefold().split())


def command_text(value: str | None) -> str:
    """The command as it is kept and shown: «аренда», «!аренда» and «/аренда» are all «!аренда»; "" when empty."""
    words = " ".join((value or "").split()).lstrip("!/. ")
    return f"!{words}" if words else ""


def match_buyer_command(message: str | None, command: str | None) -> tuple[bool, str]:
    """(is it this command, the rest of the message). Without «!» a message is never a command."""
    raw_message = (message or "").strip()
    words = normalize_buyer_command(command_text(command)).split()
    if not words:
        return False, ""
    match = re.match(r"^" + r"\s+".join(re.escape(word) for word in words) + r"(?=$|[\s#№.!?,;:])", raw_message,
                     flags=re.IGNORECASE)
    if match is None:
        return False, ""
    return True, raw_message[match.end():].lstrip(_TAIL).strip()


def is_only_command(message: str | None, command: str | None) -> bool:
    """The message is the command alone or with an order number."""
    matched, rest = match_buyer_command(message, command)
    rest = rest.rstrip(_TAIL)
    return matched and (not rest or _ORDER_ONLY.fullmatch(rest) is not None)


def taken_command(session, account_id: int, command: str, own: str) -> str | None:
    """What to tell the seller when the command already stands somewhere in the bot or in a plugin.

    ``own`` is the place being edited: "status", "chat:<id>", "<plugin>:<key>".
    """
    from database.models import AccountSettings, ChatCommand
    from plugin_platform import registry
    from services.status_service import status_command_for

    wanted = normalize_buyer_command(command_text(command))
    settings = session.query(AccountSettings).filter_by(account_id=account_id).first()
    if own != "status" and settings is not None and status_command_for(settings) == wanted:
        return "Такая команда уже есть в разделе «Статус продавца». Напишите другую."
    for item in session.query(ChatCommand).filter_by(account_id=account_id):
        if own != f"chat:{item.id}" and normalize_buyer_command(command_text(item.command)) == wanted:
            return "Такая команда уже есть в разделе «Мои команды». Напишите другую."
    for plugin, item in registry.buyer_commands(session, account_id):
        if own != f"{plugin.slug}:{item.key}" and normalize_buyer_command(command_text(item.command)) == wanted:
            return f"Такая команда уже есть: {plugin.name}. Напишите другую."
    return None


async def check_command(account_id: int, command: str, own: str) -> str | None:
    def check() -> str | None:
        from database.session import get_session_sync

        with get_session_sync() as session:
            return taken_command(session, account_id, command, own)

    return await asyncio.to_thread(check)
