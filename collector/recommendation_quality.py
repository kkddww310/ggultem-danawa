import re


BAD_RECOMMENDATION_KEYWORDS = (
    "무상제공",
    "노출 의무",
    "협찬",
    "유료광고",
    "추천 이유 명시되지 않음",
    "추천 이유 없음",
    "이유 없음",
    "비추천",
    "추천하지 않",
    "비추",
    "더 저렴한",
    "직접 명시되어 있어 확정 가능",
    "제목과 설명에",
    "광고 포함",
    "당황스럽",
)

_SIMPLE_FACT_PATTERNS = (
    re.compile(
        r"^(?:look\d*)?(?:상의|하의|아우터|이너|라이너|착장|코디)"
        r"(?:로|으로)?(?:소개|착용|매치)(?:된|됨|해요|합니다)?$"
    ),
    re.compile(r"^직접구매한[가-힣a-z0-9]{1,30}(?:입니다|이에요|예요)?$"),
    re.compile(r"^내돈내산(?:으로)?구매한[가-힣a-z0-9]{1,30}(?:입니다|이에요|예요)?$"),
)


def _compact_text(value):
    return re.sub(r"[^0-9a-z가-힣]+", "", str(value or "").lower())


def is_simple_outfit_or_purchase_fact(text):
    compact = _compact_text(text)
    return bool(compact) and any(pattern.fullmatch(compact) for pattern in _SIMPLE_FACT_PATTERNS)


def is_bad_recommendation(reason=None, evidence=None, pros=None):
    reason_text = str(reason or "").strip()
    evidence_text = str(evidence or "").strip()
    combined = _compact_text(f"{reason_text} {evidence_text}")
    if any(_compact_text(keyword) in combined for keyword in BAD_RECOMMENDATION_KEYWORDS):
        return True

    if isinstance(pros, str):
        has_pros = bool(pros.strip())
    else:
        has_pros = any(str(pro or "").strip() for pro in (pros or []))
    if has_pros:
        return False

    texts = [text for text in (reason_text, evidence_text) if text]
    return not texts or all(is_simple_outfit_or_purchase_fact(text) for text in texts)
