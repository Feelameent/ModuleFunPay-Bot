from __future__ import annotations

import html
from datetime import datetime

CAPTION_ITEMS = 5
_FIELD_NAMES = {
    "fields[summary][ru]": "Название (русский)",
    "fields[summary][en]": "Название (английский)",
    "fields[desc][ru]": "Описание (русский)",
    "fields[desc][en]": "Описание (английский)",
    "fields[payment_msg][ru]": "Сообщение после оплаты (русский)",
    "fields[payment_msg][en]": "Сообщение после оплаты (английский)",
    "fields[images]": "Картинки",
    "fields[type]": "Тип",
    "price": "Цена",
    "amount": "Количество в наличии",
    "secrets": "Товары автовыдачи",
}


def field_errors(body: dict) -> list[tuple[str, str]]:
    """FunPay names the refused fields as a list of pairs or as a dict."""
    errors = body.get("errors")
    pairs = list(errors.items()) if isinstance(errors, dict) else errors if isinstance(errors, list) else []
    return [
        (str(pair[0]), " ".join(str(pair[1]).split())[:400])
        for pair in pairs
        if isinstance(pair, (list, tuple)) and len(pair) > 1 and pair[1]
    ]


def add_error(errors: list[dict], number: int, lot: dict, result: dict) -> None:
    fields = lot.get("fields")
    fields = fields if isinstance(fields, dict) else {}
    errors.append({
        "number": number,
        "name": str(fields.get("fields[summary][ru]") or fields.get("fields[summary][en]") or "Без названия"),
        "node": lot.get("node_id"),
        "price": fields.get("price") or lot.get("price") or "—",
        "reason": " ".join(str(result.get("error") or "").split())[:400] or "неизвестная ошибка",
        "fields": result.get("field_errors") or [],
        "options": result.get("field_options") or {},
    })


def _reasons(item: dict) -> list[str]:
    if item["fields"]:
        return [f"{_FIELD_NAMES.get(field, field)}: {text}" for field, text in item["fields"]]
    return [item["reason"]]


def build_file(total: int, errors: list[dict], lang: str = "ru") -> bytes:
    from telegram.locales.translator import translate

    lines = [
        "ОШИБКИ ИМПОРТА ЛОТОВ",
        f"Сформирован: {datetime.now().astimezone():%d.%m.%Y %H:%M}",
        f"Не создано: {len(errors)} из {total}",
    ]
    lines = [translate(line, lang) for line in lines] + ["=" * 50]
    for item in errors:
        lines.extend([
            "",
            f"{item['number']}. {item['name']}",
            "   " + translate(f"Категория: https://funpay.com/lots/{item['node']}/", lang),
            "   " + translate(f"Цена: {item['price']} ₽", lang),
            *("   " + translate(f"Причина: {translate(reason, lang)}", lang) for reason in _reasons(item)),
            *("   " + translate(f"Можно выбрать ({label}): {', '.join(options)}", lang) for label, options in item["options"].items()),
        ])
    return ("\ufeff" + "\n".join(lines) + "\n").encode("utf-8")


def caption(total: int, errors: list[dict]) -> str:
    lines = [f"📄 <b>Ошибки импорта: {len(errors)} из {total}</b>", ""]
    for item in errors[:CAPTION_ITEMS]:
        lines.append(f"• {html.escape(item['name'][:40])} — {html.escape(_reasons(item)[0][:90])}")
    if len(errors) > CAPTION_ITEMS:
        lines.append(f"…и ещё {len(errors) - CAPTION_ITEMS} — в файле")
    return "\n".join(lines)


async def send(message, total: int, errors: list[dict]) -> None:
    if not errors:
        return
    from aiogram.types import BufferedInputFile

    from telegram.file_message import file_delete_markup
    from telegram.locales import get_lang

    name = f"lot_import_errors_{datetime.now():%Y-%m-%d_%H-%M-%S}.txt"
    await message.answer_document(
        BufferedInputFile(build_file(total, errors, get_lang(message.from_user.id)), filename=name),
        caption=caption(total, errors), parse_mode="HTML", reply_markup=file_delete_markup(),
    )
