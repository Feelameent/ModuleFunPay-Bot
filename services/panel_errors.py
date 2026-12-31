from __future__ import annotations

import re

_INSUFFICIENT_BALANCE_PATTERNS = (
    r"\binsufficient\s+(?:(?:account|user|wallet)\s+)?(?:funds?|balance|credits?|money)\b",
    r"\bnot\s+enough\s+(?:(?:account|user|wallet)\s+)?(?:funds?|balance|credits?|money)\b",
    r"\b(?:funds?|balance|credits?)\s+(?:is\s+|are\s+)?(?:insufficient|not\s+enough|not\s+sufficient)\b",
    r"\b(?:do\s+not|don.?t)\s+have\s+enough\s+(?:funds?|balance|credits?|money)\b",
    r"\bbalance\s+(?:is\s+)?too\s+low\b",
    r"\blow\s+balance\b",
    r"\bнедостаточн(?:о|ый|ая|ые)\s+(?:средств|денег|баланс[а-я]*)\b",
    r"\bне\s+хватает\s+(?:средств|денег|баланс[а-я]*)\b",
    r"\b(?:средств|денег|баланса)\s+(?:на\s+(?:балансе|сч[её]те)\s+)?(?:недостаточно|не\s+хватает)\b",
    r"\bнизк(?:ий|ого)\s+баланс[а-я]*\b",
)


def is_insufficient_balance_error(message: object) -> bool:
    # Panels also answer with a code: «neworder.error.not_enough_funds», «INSUFFICIENT-BALANCE».
    normalized = re.sub(r"(?:[\s_\-]|\.(?=\w))+", " ", str(message or "").casefold()).strip()
    return bool(normalized) and any(
        re.search(pattern, normalized, flags=re.IGNORECASE)
        for pattern in _INSUFFICIENT_BALANCE_PATTERNS
    )
