"""Vietnamese query normalization, synonym expansion, and multi-intent splitting."""

from __future__ import annotations

import re

# Order matters: longer multi-word abbreviations before single-word ones.
ABBREVIATION_MAP: tuple[tuple[str, str], ...] = (
    (r"\bng\s*lđ\b", "người lao động"),
    (r"\bnglđ\b", "người lao động"),
    (r"\bngld\b", "người lao động"),
    (r"\bnlđ\b", "người lao động"),
    (r"\bnld\b", "người lao động"),
    (r"\bnsdlđ\b", "người sử dụng lao động"),
    (r"\bnsdld\b", "người sử dụng lao động"),
    (r"\bhđlđ\b", "hợp đồng lao động"),
    (r"\bhdld\b", "hợp đồng lao động"),
    (r"\bbhxh\b", "bảo hiểm xã hội"),
    (r"\bbhyt\b", "bảo hiểm y tế"),
    (r"\bbhtn\b", "bảo hiểm thất nghiệp"),
    (r"\bgdqp(?:-an)?\b", "giáo dục quốc phòng an ninh"),
    (r"\bgdtc\b", "giáo dục thể chất"),
    (r"\bkltn\b", "khóa luận tốt nghiệp"),
    (r"\bđtb\b", "điểm trung bình"),
    (r"\bdtb\b", "điểm trung bình"),
    (r"\bctđt\b", "chương trình đào tạo"),
    (r"\bctdt\b", "chương trình đào tạo"),
    (r"\bntn\b", "như thế nào"),
    (r"\bđc\b", "được"),
    (r"\bdc\b", "được"),
    (r"\bko\b", "không"),
    (r"\bkhong\b", "không"),
    (r"\bk\b", "không"),
    (r"\bvs\b", "với"),
    (r"\bsv\b", "sinh viên"),
    (r"\bgv\b", "giảng viên"),
    (r"\btc\b", "tín chỉ"),
    (r"\bhk\b", "học kỳ"),
    (r"\bxử\s+lí\b", "xử lý"),
    (r"\blí\b", "lý"),
)

# Map everyday phrases to canonical legal/university terms for better recall.
SYNONYM_HINTS: tuple[tuple[str, str], ...] = (
    (r"nghỉ\s+không\s+phép|tự\s+ý\s+nghỉ|bỏ\s+làm|trốn\s+làm", "tự ý bỏ việc kỷ luật sa thải"),
    (r"đuổi\s+việc|cho\s+nghỉ\s+việc", "xử lý kỷ luật sa thải đơn phương chấm dứt hợp đồng"),
    (r"làm\s+thêm|tăng\s+ca", "làm thêm giờ"),
    (r"nghỉ\s+đẻ|sinh\s+con", "nghỉ thai sản"),
    (r"đuổi\s+học", "buộc thôi học"),
    (r"bảo\s+lưu", "nghỉ học tạm thời"),
    (r"chấm\s+lại|xem\s+lại\s+điểm", "phúc khảo bài thi"),
    (r"thi\s+thay", "thi hộ"),
)

_MULTI_QUESTION_SPLIT_RE = re.compile(
    r"(?:\s*[;\n]+\s*|\s+(?:đồng thời|ngoài ra|với lại|bên cạnh đó|và cho biết|và hỏi thêm)\s+)",
    re.IGNORECASE,
)
_CONJUNCTION_SPLIT_RE = re.compile(
    r"\s+(?:và|còn|nhưng)\s+",
    re.IGNORECASE,
)


def normalize_query(query: str) -> str:
    """Expand common Vietnamese abbreviations and informal spelling."""
    text = " ".join(query.strip().split())
    for pattern, replacement in ABBREVIATION_MAP:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    return text


def expand_domain_terms(query: str) -> str:
    """Append canonical Vietnamese legal/academic synonyms when colloquial phrases appear."""
    normalized = normalize_query(query)
    hints: list[str] = []
    lowered = normalized.lower()
    for pattern, extra in SYNONYM_HINTS:
        if re.search(pattern, lowered, flags=re.IGNORECASE):
            hints.append(extra)
    if not hints:
        return normalized
    return f"{normalized} ({'; '.join(hints)})"


def _looks_like_clause(part: str) -> bool:
    words = [w for w in part.strip().split() if w]
    return len(part.strip()) >= 12 and len(words) >= 3


_SUMMARY_INTENT_RE = re.compile(
    r"(?:tóm\s*tắt|tóm\s*gọn|tổng\s*hợp\s*(?:lại|nhanh|các\s*ý)?|khái\s*quát|rút\s*gọn|"
    r"ý\s*chính|điểm\s*chính|nội\s*dung\s*chính|mấu\s*chốt|tổng\s*kết|"
    r"ngắn\s*gọn|nói\s*nhanh|trình\s*bày\s*nhanh|giải\s*thích\s*ngắn)",
    re.IGNORECASE,
)


def detect_response_mode(query: str) -> str:
    """Detect whether the user is asking for a concise summary of key information."""
    normalized = normalize_query(query)
    if _SUMMARY_INTENT_RE.search(normalized):
        return "summary"
    return "standard"


def split_subqueries(query: str, max_subqueries: int = 3) -> list[str]:
    """Split a compound Vietnamese query into up to `max_subqueries` standalone intents."""
    normalized = normalize_query(query)
    if not normalized:
        return []

    # 1. Explicit multiple questions separated by '?'
    if normalized.count("?") >= 2:
        parts = [p.strip(" ,;.") for p in normalized.split("?") if _looks_like_clause(p)]
        if len(parts) >= 2:
            return [f"{p}?" for p in parts[:max_subqueries]]

    # 2. Explicit multi-intent separators (newlines, semicolons, "đồng thời", "ngoài ra"...)
    explicit = [p.strip(" ,;.") for p in _MULTI_QUESTION_SPLIT_RE.split(normalized) if _looks_like_clause(p)]
    if len(explicit) >= 2:
        return explicit[:max_subqueries]

    # 3. Single sentence joined by "và" / "còn" when BOTH sides look like distinct intents
    parts = [p.strip(" ,;.") for p in _CONJUNCTION_SPLIT_RE.split(normalized)]
    question_markers = (
        "như thế nào", "thế nào", "bao nhiêu", "bao lâu", "khi nào", "trường hợp nào",
        "có được", "có phải", "khác gì", "điều kiện", "quy định", "xử lý", "phân loại",
        "là gì", "ở đâu", "ai ", "đúng không", "ra sao",
    )
    if len(parts) >= 2 and all(_looks_like_clause(p) for p in parts):
        # Only split on 'và'/'còn' if there are clear multi-intent cues or long distinct clauses
        has_cue = any(any(m in p.lower() for m in question_markers) for p in parts)
        if has_cue and (len(parts[0].split()) >= 5 and len(parts[1].split()) >= 5):
            return parts[:max_subqueries]

    return [normalized]
