import datetime
import html
import re
from typing import Optional
from src.config import LOCAL_TZ, get_hcm_yesterday_range

# Các từ khóa đầu mục quen thuộc để nhận diện chắc chắn tin Tổng thể
REPORT_KEYWORDS = [
    "niw",
    "80% base",
    "10% business",
    "tài chính",
    "thay nhớt",
    "background check",
    "backgroud check",
    "tổ chức",
    "tahk",
    "bot sam",
    "willing job",
    "job office",
    "bác sĩ gia đình",
    "linkedin",
]


def clean_teams_html_to_lines(raw_content: str) -> list[str]:
    """Làm sạch HTML của MS Teams và tách thành từng dòng sạch."""
    if not raw_content:
        return []
    text = raw_content
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</(p|div|li|tr|h[1-6])>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<li[^>]*>", "- ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).replace("\xa0", " ")
    return [line.strip() for line in text.splitlines() if line.strip()]


def is_tong_the_message(lines: list[str]) -> bool:
    """
    Kiểm tra chặt chẽ để KHÔNG lấy lộn tin chat bình thường:
    1. Dòng 1 phải là tiêu đề 'Tổng thể:' / 'TỔNG THỂ:' đứng riêng (không phải câu dài chứa chữ tổng thể).
    2. Phần thân có ít nhất 1 dòng bullet (+ / - / •) HOẶC chứa >= 2 từ khóa báo cáo.
    """
    if len(lines) < 2:
        return False

    first_line = lines[0].strip()
    header_pattern = r"^tổng\s*thể(\s+\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?)?\s*:?$"
    if not re.match(header_pattern, first_line, re.IGNORECASE):
        return False

    body_lines = lines[1:]
    body_lower = "\n".join(body_lines).lower()

    has_bullet = any(re.match(r"^[+\-•]\s*\S+", line) for line in body_lines)
    keyword_hits = sum(1 for kw in REPORT_KEYWORDS if kw in body_lower)

    return has_bullet or keyword_hits >= 2


def parse_iso_to_hcm(iso_str: str) -> Optional[datetime.datetime]:
    """Chuyển ISO UTC timestamp từ Teams về múi giờ Việt Nam (UTC+7)."""
    if not iso_str:
        return None
    try:
        norm = iso_str.strip().replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(norm)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(LOCAL_TZ)
    except Exception:
        return None


def _parse_dom_yesterday_time(header_text: str, yesterday_date: datetime.date) -> Optional[datetime.datetime]:
    """Nếu đọc từ DOM (không có ISO), kiểm tra chữ 'Hôm qua'/'Yesterday' kèm giờ phút (vd: 9:26 CH)."""
    if not header_text:
        return None
    if not re.search(r"Hôm\s*qua|Yesterday", header_text, re.IGNORECASE):
        return None
    if re.search(r"Hôm\s*nay|Today", header_text, re.IGNORECASE):
        return None

    hour, minute = 0, 0
    m = re.search(r"(\d{1,2}):(\d{2})\s*(SA|CH|AM|PM)?", header_text, re.IGNORECASE)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2))
        ampm = (m.group(3) or "").upper()
        if ampm in ("CH", "PM") and hour < 12:
            hour += 12
        elif ampm in ("SA", "AM") and hour == 12:
            hour = 0

    dt = datetime.datetime.combine(yesterday_date, datetime.time(hour, minute))
    if hasattr(LOCAL_TZ, "localize"):
        return LOCAL_TZ.localize(dt)
    return dt.replace(tzinfo=LOCAL_TZ)


def pick_yesterday_tong_the(
    raw_messages: list[dict],
) -> tuple[Optional[list[str]], Optional[datetime.datetime]]:
    """
    Lọc lấy đúng tin nhắn 'Tổng thể' phát sinh trong trọn vẹn ngày hôm qua (00:00 - 23:59 UTC+7).
    Nếu hôm qua có nhiều bản -> lấy bản muộn nhất.
    """
    start_vn, end_vn = get_hcm_yesterday_range()
    print(
        f"🕒 Khung thời gian lọc (giờ VN UTC+7): "
        f"{start_vn.strftime('%d/%m/%Y %H:%M:%S')} -> {end_vn.strftime('%d/%m/%Y %H:%M:%S')}"
    )

    candidates = []
    for msg in raw_messages:
        msg_time_vn = parse_iso_to_hcm(msg.get("timestamp_iso", ""))
        if msg_time_vn:
            if not (start_vn <= msg_time_vn <= end_vn):
                continue
        else:
            msg_time_vn = _parse_dom_yesterday_time(
                msg.get("header_text", ""), start_vn.date()
            )
            if not msg_time_vn:
                continue

        lines = clean_teams_html_to_lines(msg.get("content", ""))
        if is_tong_the_message(lines):
            candidates.append((msg_time_vn, lines))

    if not candidates:
        return None, None

    candidates.sort(key=lambda item: item[0])
    chosen_time, chosen_lines = candidates[-1]
    return chosen_lines, chosen_time