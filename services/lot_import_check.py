from __future__ import annotations

import logging

from services import lot_publisher

logger = logging.getLogger("services.lot_import_check")

MAX_OPTIONS = 40


def _norm(value) -> str:
    return " ".join(str(value or "").split()).casefold()


def _find_option(param: dict, value) -> dict | None:
    """An option by its FunPay value or by the text the seller sees («Подписчики»)."""
    raw = str(value)
    return next((o for o in param["options"] if str(o["v"]) == raw), None) or next(
        (o for o in param["options"] if _norm(o["t"]) == _norm(raw)), None
    )


def _options(param: dict) -> list[str]:
    if param["kind"] != "select":
        return []
    texts = [str(o["t"]) for o in param["options"]]
    return texts[:MAX_OPTIONS] + (["…"] if len(texts) > MAX_OPTIONS else [])


def _walk(spec: dict, fields: dict):
    """Section fields in form order; a dependent one is judged by the answers before it."""
    answers: dict = {}
    pending = list(spec["params"])
    while pending:
        # A field may stand in the form above the one it depends on: it waits for its parents.
        waiting = {p["id"] for p in pending}
        param = next(
            (p for p in pending if not waiting & {str(c.get("id")) for c in p.get("conditions") or []} - {p["id"]}),
            pending[0],
        )
        pending.remove(param)
        value = fields.get(param["name"])
        visible = lot_publisher.is_visible(param, spec, answers)
        option = None
        if visible and value not in (None, ""):
            if param["kind"] == "check":
                option = param["options"][0]
            elif param["kind"] == "select":
                option = _find_option(param, value)
            if option:
                answers[f"p:{param['name']}"] = option
        yield param, value, visible, option


def prepare(lot: dict, spec: dict) -> tuple[dict, dict | None]:
    """The lot with FunPay's own values, and the refusal when a value is not in the section's list."""
    fields = dict(lot.get("fields") or {})
    wrong: list[tuple[str, str]] = []
    empty: list[tuple[str, str]] = []
    for param, value, visible, option in _walk(spec, fields):
        name = param["name"]
        if not visible:
            if name in fields:
                fields[name] = ""
        elif param["kind"] == "select":
            if option:
                fields[name] = option["v"]
            elif value in (None, ""):
                empty.append((name, "Поле не заполнено"))
            else:
                wrong.append((name, f"Нет варианта «{str(value)[:60]}»"))
    if not wrong:
        # Only FunPay knows whether an empty field is required, so the lot is still sent.
        return {**lot, "fields": fields}, None
    return lot, explain({
        "success": False, "lot_id": None, "error": "Неверно заполнены поля раздела", "field_errors": wrong + empty,
    }, spec)


def explain(result: dict, spec: dict) -> dict:
    """Name the refused fields as in the form and list what can be chosen there."""
    params = {p["name"]: p for p in spec["params"]}
    rows, options = [], {}
    for name, text in result.get("field_errors") or []:
        param = params.get(name)
        label = (param or {}).get("label") or name
        rows.append((label, text))
        if param and _options(param):
            options[label] = _options(param)
    return {**result, "field_errors": rows, "field_options": options}


class ImportChecker:
    """Creates lots of one import; the form of every section is opened once."""

    def __init__(self, account):
        self.account = account
        self.specs: dict[int, dict | None] = {}
        self.refused: dict[int, str] = {}

    def _spec(self, node_id: int) -> dict | None:
        if node_id not in self.specs:
            self.specs[node_id] = None
            try:
                form = self.account.get_node_form_options(node_id)
                if form:
                    self.specs[node_id] = lot_publisher.build_spec(node_id, "", form)
            except lot_publisher.PublishError as error:
                self.refused[node_id] = str(error)
            except Exception as error:
                logger.warning("Lot import: form of section %s not read: %s", node_id, type(error).__name__)
        return self.specs[node_id]

    def create(self, lot: dict) -> dict:
        try:
            node_id = int(lot.get("node_id") or 0)
        except (TypeError, ValueError):
            node_id = 0
        spec = self._spec(node_id) if node_id and isinstance(lot.get("fields"), dict) else None
        if node_id in self.refused:
            return {"success": False, "lot_id": None, "error": self.refused[node_id]}
        if spec is None:  # no form: FunPay checks the lot itself, as before
            return self.account.create_lot(lot)
        try:
            ready, refusal = prepare(lot, spec)
        except Exception as error:
            logger.warning("Lot import: fields of section %s not checked: %s", node_id, type(error).__name__)
            return self.account.create_lot(lot)
        if refusal:
            return refusal
        result = self.account.create_lot(ready)
        return result if result.get("success") else explain(result, spec)


def describe(lot: dict) -> dict:
    """Export: every field of the section, hidden ones included, with names people can read."""
    form = lot.pop("form", None)
    if not form or not isinstance(lot.get("fields"), dict):
        return lot
    fields, rows = dict(lot["fields"]), []
    try:
        spec = lot_publisher.build_spec(int(lot.get("node_id") or 0), "", form)
        for param, value, visible, option in _walk(spec, lot["fields"]):
            fields.setdefault(param["name"], "")
            shown = option["t"] if option else "" if value is None else str(value)
            rows.append({"field": param["name"], "name": param["label"], "value": shown, "hidden": not visible})
    except Exception as error:
        logger.warning("Lot export: fields of lot %s not described: %s", lot.get("lot_id"), type(error).__name__)
        return lot
    return {**lot, "fields": fields, "params": rows}
