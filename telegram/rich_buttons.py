"""Telegram's new buttons: they are part of the message, not a keyboard under it (Bot API 10.3).

Every screen is still written the usual way (HTML text and an inline keyboard) and is converted here, on
its way out; on the way back such a message looks ordinary again. When Telegram refuses the converted message,
the usual one is sent. ``TELEGRAM_RICH_BUTTONS=0`` brings the old buttons back.
"""
from __future__ import annotations

import html
import json
import logging
import os
import re
from collections import OrderedDict
from typing import Any

from aiogram.client.default import Default
from aiogram.methods import EditMessageReplyMarkup, EditMessageText, SendMessage, SendRichMessage
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, InputRichMessage, MessageEntity
from aiogram.utils.text_decorations import html_decoration

logger = logging.getLogger("telegram.rich_buttons")

MAX_IN_ROW = 8
_REMEMBERED = 2000
_BLOCK_RE = re.compile(r"(<blockquote(?: expandable)?>.*?</blockquote>|<pre>.*?</pre>)", re.S)
_DIVIDER_RE = re.compile(r"\n?^(?:<[^>\n]+>)*[━─]{5,}(?:</[a-z]+>)*$\n?", re.M)
_CODE_RE = re.compile(r"<code>(.*?)</code>", re.S)
_SPOILER_RE = re.compile(r'<span class="tg-spoiler">(.*?)</span>', re.S)


def enabled() -> bool:
    return os.getenv("TELEGRAM_RICH_BUTTONS", "1").strip().lower() in ("1", "true", "yes", "on")


def _lines(text: str) -> str:
    """A line break inside <code> would end the block, so each line gets its own <code>."""
    text = _CODE_RE.sub(lambda m: "\n".join(f"<code>{line}</code>" if line else "" for line in m[1].split("\n")), text)
    return text.replace("\n", "<br>")


def body_html(text: str) -> str:
    text = _SPOILER_RE.sub(r"<tg-spoiler>\1</tg-spoiler>", text.replace("\r\n", "\n"))
    parts = []
    for part in _BLOCK_RE.split(text):
        if part.startswith("<pre>"):
            parts.append(part)
        elif part.startswith("<blockquote"):
            opening, inner = part.split(">", 1)
            parts.append(f"{opening}>{_lines(inner.removesuffix('</blockquote>').strip())}</blockquote>")
        else:
            pieces = [piece.strip("\n") for piece in _DIVIDER_RE.split(part)]
            parts.append("<hr/>".join(f"<p>{_lines(piece)}</p>" if piece.strip() else "" for piece in pieces))
    return "".join(parts)


def _button_html(button: InlineKeyboardButton) -> str | None:
    if button.callback_data is not None:
        kind = f'type="callback_data" data="{html.escape(button.callback_data)}"'
    elif button.url:
        kind = f'type="url" url="{html.escape(button.url)}"'
    elif button.web_app:
        kind = f'type="web_app" url="{html.escape(button.web_app.url)}"'
    elif button.copy_text:
        kind = f'type="copy_text" text="{html.escape(button.copy_text.text)}"'
    else:
        return None
    style = f' style="{button.style}"' if button.style else ""
    icon = f'<tg-emoji emoji-id="{button.icon_custom_emoji_id}">⭐</tg-emoji> ' if button.icon_custom_emoji_id else ""
    label = html.escape(" ".join(button.text.split()), quote=False)
    return f"<tg-button {kind}{style}>{icon}{label}</tg-button>"


def buttons_html(markup: InlineKeyboardMarkup) -> str | None:
    rows = []
    for row in markup.inline_keyboard:
        buttons = [_button_html(button) for button in row]
        if None in buttons or len(buttons) > MAX_IN_ROW:
            return None
        if buttons:
            # no align: aligned buttons shrink to their text, these fill the width
            rows.append(f'<tg-button-row>{"".join(b for b in buttons if b)}</tg-button-row>')
    return "".join(rows)


_texts: OrderedDict[tuple[Any, Any], tuple[str, list[dict]]] = OrderedDict()


def _remember(chat_id: Any, message_id: Any, text: tuple[str, list[dict]]) -> None:
    _texts[(chat_id, message_id)] = text
    _texts.move_to_end((chat_id, message_id))
    while len(_texts) > _REMEMBERED:
        _texts.popitem(last=False)


def _known_body(chat_id: Any, message_id: Any) -> str | None:
    """The keyboard cannot be changed alone, so the text of the message is sent again with it."""
    if (chat_id, message_id) not in _texts:
        return None
    text, entities = _texts[(chat_id, message_id)]
    return body_html(html_decoration.unparse(text, [MessageEntity(**entity) for entity in entities]))


def convert(method: Any, bot: Any) -> Any | None:
    """The same message with the buttons and a thin line inside, or None when it has to stay as it is."""
    from telegram.expandable_quotes import _is_html

    markup = getattr(method, "reply_markup", None)
    inside = markup if isinstance(markup, InlineKeyboardMarkup) and markup.inline_keyboard else None
    if inside is None and not _DIVIDER_RE.search(getattr(method, "text", None) or ""):
        return None  # nothing to draw in the new way: no buttons and no line
    if isinstance(method, EditMessageReplyMarkup):
        body = _known_body(method.chat_id, method.message_id)
    elif isinstance(method, (SendMessage, EditMessageText)) and isinstance(method.text, str) and not method.entities:
        body = body_html(method.text if _is_html(method, "entities", bot) else html.escape(method.text, quote=False))
    else:
        return None
    buttons = buttons_html(inside) if inside else ""
    if not body or buttons is None:
        return None
    preview = getattr(method, "link_preview_options", None)
    picture = getattr(preview, "url", None)
    if picture and not isinstance(method, EditMessageReplyMarkup):  # the photo of a buyer's message
        body += f'<img src="{html.escape(picture)}"/>'
    message = InputRichMessage(html=body + buttons)
    if isinstance(method, SendMessage):
        kept = {
            name: value for name in SendRichMessage.model_fields
            if name not in ("rich_message", "reply_markup")
            and (value := getattr(method, name, None)) is not None and name in method.model_fields_set
            and not isinstance(value, Default)  # aiogram fills these in itself
        }
        return SendRichMessage(**kept, rich_message=message, reply_markup=None if inside else markup)
    return EditMessageText(
        chat_id=method.chat_id, message_id=method.message_id, inline_message_id=method.inline_message_id,
        rich_message=message, parse_mode=None, link_preview_options=None,
    )


_ENTITY_OF = {
    "bold": "bold", "italic": "italic", "underline": "underline", "strikethrough": "strikethrough",
    "spoiler": "spoiler", "code": "code", "url": "text_link", "custom_emoji": "custom_emoji",
    "text_mention": "text_mention",
}


class _UsualText:
    """Rich blocks written back as the text and entities of an ordinary message."""

    def __init__(self) -> None:
        self.text = ""
        self.entities: list[dict] = []

    def _length(self) -> int:
        return len(self.text.encode("utf-16-le")) // 2

    def _wrapped(self, kind: str, add, **extra) -> None:
        position, start = len(self.entities), self._length()
        add()
        if self._length() > start:
            self.entities.insert(position, {"type": kind, "offset": start, "length": self._length() - start, **extra})

    def rich(self, part: Any) -> None:
        if isinstance(part, str):
            self.text += part
        elif isinstance(part, list):
            for item in part:
                self.rich(item)
        elif isinstance(part, dict):
            inner = part.get("text", part.get("alternative_text", ""))
            kind = _ENTITY_OF.get(part.get("type", ""))
            if kind is None:
                self.rich(inner)
                return
            extra = {key: part[key] for key in ("url", "custom_emoji_id", "user") if key in part}
            self._wrapped(kind, lambda: self.rich(inner), **extra)

    def blocks(self, blocks: list[dict]) -> None:
        first = True
        for block in blocks:
            kind = block.get("type")
            if kind == "buttons":
                continue
            if not first:
                self.text += "\n"
            first = False
            if kind == "divider":
                self.text += "━" * 12
            elif kind in ("blockquote", "expandable_blockquote"):
                self._wrapped(kind, lambda: self.blocks(block.get("blocks") or []))
            elif kind == "pre":
                self._wrapped("pre", lambda: self.rich(block.get("text", "")))
            else:
                self.rich(block.get("text", ""))


def _plain(part: Any) -> str:
    text = _UsualText()
    text.rich(part)
    return text.text


def loads(raw: str | bytes) -> Any:
    """Messages with the new buttons reach the bot as ordinary ones, with a text and a keyboard.

    aiogram 3.29 cannot read button blocks at all, and the handlers look at the pressed message: the question
    before a reset, for one, is asked only when the button is found in its keyboard.
    """
    raw = raw if isinstance(raw, str) else raw.decode("utf-8")
    if "rich_message" not in raw:
        return json.loads(raw)
    return json.loads(raw, object_hook=_as_usual)


def _as_usual(message: dict) -> dict:
    rich = message.get("rich_message")
    if not isinstance(rich, dict) or "message_id" not in message:
        return message
    del message["rich_message"]
    blocks = rich.get("blocks") or []
    text = _UsualText()
    text.blocks(blocks)
    message["text"], message["entities"] = text.text, text.entities
    rows = [
        [{**button, "text": _plain(button.get("text", ""))} for button in block.get("buttons") or []]
        for block in blocks if block.get("type") == "buttons"
    ]
    if rows:
        message["reply_markup"] = {"inline_keyboard": rows}
    _remember((message.get("chat") or {}).get("id"), message["message_id"], (text.text, text.entities))
    return message


def install(bot: Any) -> None:
    from aiogram.client.session.middlewares.base import BaseRequestMiddleware
    from aiogram.exceptions import TelegramBadRequest

    class RichButtonsMiddleware(BaseRequestMiddleware):
        async def __call__(self, make_request, bot, method):  # type: ignore[override]
            converted = None
            try:
                converted = convert(method, bot) if enabled() else None
            except Exception as error:
                logger.warning("new buttons skipped: %s", type(error).__name__)
            if converted is None:
                return await make_request(bot, method)
            try:
                return await make_request(bot, converted)
            except TelegramBadRequest as error:
                reason = str(error).lower()
                if "not modified" in reason or "not found" in reason:
                    raise
                logger.warning("Telegram refused the new buttons, the usual ones are sent: %s", error.message)
                return await make_request(bot, method)

    session = getattr(bot, "session", None)
    if session is not None:
        session.middleware(RichButtonsMiddleware())
        for each in (session, getattr(session, "fallback", None)):
            if each is not None:
                each.json_loads = loads
