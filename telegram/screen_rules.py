"""Rules every screen follows, the plugins' ones too.

«Отмена» is always red and «Назад» always grey. A screen that waits for an input is only the request
itself: no title above it. Explanations under the request are separated by a line. Applied to each outgoing message before it is translated.
"""
from __future__ import annotations

import html
import logging
import re
from typing import Any

from aiogram.types import InlineKeyboardMarkup

from telegram.keyboards.ui import section_separator

logger = logging.getLogger("telegram.screen_rules")

_CANCEL = {"отмена", "cancel", "скасувати", "скасування"}
_BACK = {"назад", "back"}
_LETTERS_RE = re.compile(r"[^\w ]+")
_PROMPT_RE = re.compile(
    r"\A(?P<title>[^\n]+)\n(?:(?:<[^>]+>)*[━─]{5,}(?:</[a-z]+>)*\n)?\n*"
    r"(?:⬇️ *)?(?P<prompt>(?:<b>)?(?:Введите|Отправьте|Укажите)\b.*)\Z",
    re.S,
)
_ICON_RE = re.compile(r"\A(?:<[^>]+>)*([^\w\s<&]+)")


def _word(text: str | None) -> str:
    return " ".join(_LETTERS_RE.sub(" ", text or "").lower().split())


def is_cancel(text: str | None) -> bool:
    return _word(text) in _CANCEL


def style_buttons(markup: InlineKeyboardMarkup) -> InlineKeyboardMarkup:
    changed, rows = False, []
    for row in markup.inline_keyboard:
        new_row = []
        for button in row:
            word = _word(button.text)
            style = "danger" if word in _CANCEL else None if word in _BACK else button.style
            if style != button.style:
                button, changed = button.model_copy(update={"style": style}), True
            new_row.append(button)
        rows.append(new_row)
    return InlineKeyboardMarkup(inline_keyboard=rows) if changed else markup


_PAGE_RE = re.compile(
    r"\A.*Всего страниц: <code>(\d+)</code>\n+(?:⬇️ *)?(?:Введите|Отправьте) номер (?:нужной )?страницы[:.]?\s*\Z", re.S,
)


def input_prompt(text: str) -> str:
    """«⏱ Задержка ━━━ ⬇️ Введите задержку» → «⏱ Введите задержку»; errors keep their first line."""
    return _divide(_only_request(text))


def _divide(text: str) -> str:
    """«Введите номер карты», an empty line, «Формат: …»: a line goes between them."""
    match = _DETAILS_RE.match(text)
    if match is None:
        return text
    return f"{match[1]}\n{section_separator(html.unescape(re.sub(r'<[^>]+>', '', match[1])))}\n{match[2]}"


def _only_request(text: str) -> str:
    if (page := _PAGE_RE.match(text)) is not None:
        return f"📄 Отправьте номер страницы от <code>1</code> до <code>{page[1]}</code>."
    match = _PROMPT_RE.match(text)
    if match is None:
        return text
    title = re.sub(r"<[^>]+>", "", match["title"]).strip()
    if title.startswith(("❌", "⚠️")):
        return text
    icon = _ICON_RE.match(match["title"])
    return f"{icon[1] if icon else '✏️'} {match['prompt']}"


_DETAILS_RE = re.compile(
    r"\A((?:<[^>]+>)*[^\w<\n]*(?:<[^>]+>)*(?:Введите|Отправьте|Укажите)\b[^\n]*)\n{2,}(.+)\Z", re.S,
)


def apply(method: Any) -> None:
    markup = getattr(method, "reply_markup", None)
    if not isinstance(markup, InlineKeyboardMarkup):
        return
    method.reply_markup = style_buttons(markup)
    text = getattr(method, "text", None)
    buttons = [button for row in markup.inline_keyboard for button in row]
    if isinstance(text, str) and any(is_cancel(button.text) for button in buttons):
        method.text = input_prompt(text)


def install(bot: Any) -> None:
    from aiogram.client.session.middlewares.base import BaseRequestMiddleware

    class ScreenRulesMiddleware(BaseRequestMiddleware):
        async def __call__(self, make_request, bot, method):  # type: ignore[override]
            try:
                apply(method)
            except Exception as error:
                logger.debug("screen rules skipped: %s", type(error).__name__)
            return await make_request(bot, method)

    session = getattr(bot, "session", None)
    if session is not None:
        session.middleware(ScreenRulesMiddleware())
