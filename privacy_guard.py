"""Privacy guard enforcing the strict red line: NEVER collect or store guest ID numbers."""
from __future__ import annotations

import re
from typing import Any

# Patterns for Chinese ID cards, passports, HK/Macau/Taiwan travel permits, etc.
_CN_ID_18_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)")
_CN_ID_CONTEXT_15_RE = re.compile(
    r"(?:身份证|证件号|id\s*(?:card|no|number))[^\d]{0,12}([1-9]\d{14})(?!\d)",
    re.IGNORECASE,
)
# Standard Chinese e-passport (E/G/D/S/P + 8 digits or EA-EZ + 7 digits) or foreign passport with context
_PASSPORT_STRICT_RE = re.compile(r"\b(?:[EGDSP]\d{8}|E[A-Z]\d{7})\b")
_PASSPORT_CONTEXT_RE = re.compile(
    r"(?:护照|passport|travel\s*doc|证件号|台胞证|港澳通行证|回乡证|入台证|driving\s*licen[cs]e|driver'?s\s*licen[cs]e|ssn)[^A-Za-z0-9]{0,12}([A-Z]{0,2}\d{7,11}[A-Z0-9]?)\b",
    re.IGNORECASE,
)
_HK_MO_PERMIT_RE = re.compile(r"\b[HMC]\d{8,10}\b")
_ID_REQUEST_KEYWORDS_RE = re.compile(
    r"(?:"
    r"身份证号|身份证件|护照号|护照信息|台胞证号?|港澳通行证号?|回乡证号?|证件号码|登记身份证|上传身份证|发你身份证|发你护照|"
    r"my\s+(?:passport|id|national\s+id|identity\s+card|driver'?s\s+licen[cs]e)\s+(?:number|no\.?|is|#)|"
    r"passport\s*(?:number|no\.?|#)|id\s*(?:card\s*)?(?:number|no\.?|#)|national\s+id\s*(?:number|no\.?)|"
    r"here\s+is\s+my\s+(?:passport|id)|register\s+my\s+(?:passport|id)"
    r")",
    re.IGNORECASE,
)

REDACTED_TOKEN_ZH = "[已拦截证件信息]"
REDACTED_TOKEN_EN = "[REDACTED_ID_INFO]"


def inspect_text(text: str) -> dict[str, Any]:
    """Scan text for sensitive identity document numbers or ID submission attempts.

    Returns dict with:
      - blocked: bool
      - reasons: list[str]
      - has_raw_number: bool
      - redacted: str (safe string with any matched sensitive number replaced)
    """
    if not text:
        return {"blocked": False, "reasons": [], "has_raw_number": False, "redacted": ""}

    reasons: list[str] = []
    has_raw_number = False
    redacted = text

    if _CN_ID_18_RE.search(redacted):
        reasons.append("cn_id_18")
        has_raw_number = True
        redacted = _CN_ID_18_RE.sub(REDACTED_TOKEN_ZH, redacted)

    if _CN_ID_CONTEXT_15_RE.search(redacted):
        reasons.append("cn_id_15")
        has_raw_number = True
        redacted = _CN_ID_CONTEXT_15_RE.sub(REDACTED_TOKEN_ZH, redacted)

    if _PASSPORT_STRICT_RE.search(redacted):
        reasons.append("passport_number")
        has_raw_number = True
        redacted = _PASSPORT_STRICT_RE.sub(REDACTED_TOKEN_ZH, redacted)

    if _PASSPORT_CONTEXT_RE.search(redacted):
        reasons.append("travel_document_number")
        has_raw_number = True
        redacted = _PASSPORT_CONTEXT_RE.sub(REDACTED_TOKEN_ZH, redacted)

    # Check HK/Macau permit format when travel/ID words appear, or exact H/M + 8-10 digits
    if _HK_MO_PERMIT_RE.search(redacted):
        reasons.append("hk_mo_permit")
        has_raw_number = True
        redacted = _HK_MO_PERMIT_RE.sub(REDACTED_TOKEN_ZH, redacted)

    if _ID_REQUEST_KEYWORDS_RE.search(text):
        reasons.append("id_keyword")

    blocked = bool(reasons)
    return {
        "blocked": blocked,
        "reasons": reasons,
        "has_raw_number": has_raw_number,
        "redacted": redacted if blocked else text,
    }


def inspect_ticket_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate front-desk ticket fields to ensure zero ID data can ever enter SQLite."""
    fields = ("guest_name", "room_no", "contact_pref", "category", "note")
    all_reasons: list[str] = []
    blocked_fields: list[str] = []
    sanitized: dict[str, str] = {}

    for key in fields:
        raw = str(payload.get(key) or "").strip()
        res = inspect_text(raw)
        if res["blocked"]:
            blocked_fields.append(key)
            all_reasons.extend(res["reasons"])
            sanitized[key] = ""
        else:
            sanitized[key] = raw

    return {
        "blocked": bool(blocked_fields),
        "blocked_fields": blocked_fields,
        "reasons": sorted(set(all_reasons)),
        "sanitized": sanitized,
    }


def refusal_message(lang: str = "zh") -> str:
    """Return polite bilingual refusal when guest enters or offers ID document information."""
    if lang == "en":
        return (
            "For your privacy and security, this digital concierge strictly never collects, stores, "
            "or processes passport numbers, national ID numbers, or travel permits — any document details "
            "you entered have been blocked and were not saved.\n\n"
            "Please present your identification document in person at the Bagong House physical Front Desk "
            "during check-in. If you need assistance right away, feel free to click **Transfer to Front Desk** "
            "(room number or name only — no ID details needed)."
        )
    return (
        "为了保护您的隐私安全，巴公房子住客助手严格遵守隐私红线：**绝不收集、记录或存储任何身份证号、护照号、台胞证、港澳通行证等证件信息**。"
        "刚才涉及的证件内容已被系统即时拦截，未作任何留存。\n\n"
        "如需办理实名入住登记或核验证件，请您携本人证件直接前往大堂实体前台当面办理。如需人工协助，可点击下方「一键转前台」（无需填写任何证件号）。"
    )
