"""One-off (31.12.2026): an import record with ``update_lot_id`` replaces the description of an existing lot.

The owner allowed it for one run only. Remove this module and its call in import_export.py in the next version.
"""
from __future__ import annotations

import logging

from services.lot_import_report import field_errors

logger = logging.getLogger(__name__)

KEY = "update_lot_id"
_TITLE = "fields[summary][ru]"
_TEXTS = ("fields[desc][ru]", "fields[desc][en]")


def _plain(text: object) -> str:
    return " ".join(str(text or "").split())


def update_description(fp, record: dict) -> dict:
    """Only the description changes: price, stock, title and on/off state are taken from the lot itself."""
    try:
        lot_id = int(record[KEY])
        wanted = record.get("fields") or {}
        texts = {name: wanted[name] for name in _TEXTS if _plain(wanted.get(name))}
        current = fp.get_lot_fields(lot_id, raise_errors=True)
        if not current:
            return {"success": False, "lot_id": lot_id, "error": "Лот не найден на FunPay"}
        fields = current["fields"]
        if len(texts) != len(_TEXTS) or not _plain(wanted.get(_TITLE)) or _plain(fields.get(_TITLE)) != _plain(wanted[_TITLE]):
            return {"success": False, "lot_id": lot_id, "error": "Название лота не совпало, описание не изменено"}
        if any(_plain(fields.get(name)) != _plain(text) for name, text in texts.items()):
            fp.update_lot_price(
                lot_id, float(fields["price"]), active=bool(current["active"]), text_fields=texts,
            )
        return {"success": True, "lot_id": lot_id, "error": None}
    except Exception as error:
        logger.warning("Lot description was not updated: %s", error)
        return {
            "success": False, "lot_id": None, "error": str(error),
            "field_errors": field_errors({"errors": getattr(error, "field_errors", None)}),
        }
