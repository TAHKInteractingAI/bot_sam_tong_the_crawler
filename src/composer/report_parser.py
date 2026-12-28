import datetime
import html
import re
from html.parser import HTMLParser
from typing import Optional
from src import config

CALL_LOG_PATTERNS = [
    r"^đã\s+bắt\s+đầu\s+cuộc\s+gọi\b",
    r"^đã\s+kết\s+thúc\s+cuộc\s+gọi\b",
    r"^cuộc\s+gọi\s+đã\s+kết\s+thúc\b",
    r"^call\s+started\b",
    r"^call\s+ended\b",
    r"^missed\s+call\b",
    r"^cuộc\s+gọi\s+nhỡ\b",
]

MEDIA_PLACEHOLDER_PATTERNS = [
    r"^(?:loading|đang\s+tải)\.{0,3}\s+[\w\-. ]+\.(mp4|mov|avi|mkv|webm|png|jpg|jpeg|gif)$",
]

VIETNAMESE_WEEKDAYS = {
    "thứ hai": 0,
    "thứ 2": 0,
    "thứ ba": 1,
    "thứ 3": 1,
    "thứ tư": 2,
    "thứ 4": 2,
    "thứ năm": 3,
    "thứ 5": 3,
    "thứ sáu": 4,
    "thứ 6": 4,
    "thứ bảy": 5,
    "thứ 7": 5,
    "chủ nhật": 6,
}

ENGLISH_WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

ENGLISH_MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


class _TeamsHTMLTextExtractor(HTMLParser):
    """Chuyển HTML tin nhắn MS Teams thành text gốc, giữ nguyên hoa/thường, xuống dòng, bullet và URL."""

    BLOCK_TAGS = {"p", "div", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._list_depth = 0
        self._in_link = False
        self._link_href = ""
        self._link_text: list[str] = []
        self._ignore_depth = 0

    def _append(self, text: str):
        if self._in_link:
            self._link_text.append(text)
        else:
            self._parts.append(text)

    def _ensure_newline(self):
        target = self._link_text if self._in_link else self._parts
        joined = "".join(target)
        if joined and not joined.endswith("\n"):
            target.append("\n")

    def handle_starttag(self, tag: str, attrs):
        tag = tag.lower()
        attrs_dict = dict(attrs)

        if tag in {"script", "style"}:
            self._ignore_depth += 1
            return
        if self._ignore_depth > 0:
            return

        if tag == "br":
            self._append("\n")
        elif tag in {"ul", "ol"}:
            self._ensure_newline()
            self._list_depth += 1
        elif tag == "li":
            self._ensure_newline()
            indent = "  " * max(0, self._list_depth - 1)
            self._append(f"{indent}- ")
        elif tag == "a":
            self._flush_link()
            self._in_link = True
            self._link_href = (attrs_dict.get("href") or "").strip()
            self._link_text = []
        elif tag in {"img", "emoji"}:
            itemtype = (attrs_dict.get("itemtype") or "").lower()
            cls = (attrs_dict.get("class") or "").lower()
            alt = (attrs_dict.get("alt") or "").strip()
            if (tag == "emoji" or "emoji" in itemtype or "emoji" in cls) and alt and len(alt) <= 8:
                self._append(alt)

    def handle_endtag(self, tag: str):
        tag = tag.lower()
        if tag in {"script", "style"}:
            if self._ignore_depth > 0:
                self._ignore_depth -= 1
            return
        if self._ignore_depth > 0:
            return

        if tag == "a":
            self._flush_link()
        elif tag in {"ul", "ol"}:
            self._list_depth = max(0, self._list_depth - 1)
            self._ensure_newline()
        elif tag == "li" or tag in self.BLOCK_TAGS:
            self._ensure_newline()

    def handle_data(self, data: str):
        if self._ignore_depth > 0:
            return
        cleaned = data.replace("\xa0", " ")
        cleaned = re.sub(r"[ \t]*\r?\n[ \t]*", " ", cleaned)
        if cleaned:
            self._append(cleaned)

    def _flush_link(self):
        if not self._in_link:
            return
        label = "".join(self._link_text).strip()
        href = self._link_href
        self._in_link = False
        self._link_href = ""
        self._link_text = []

        if href.startswith(("http://", "https://")):
            if label and href not in label:
                self._parts.append(f"{label} ({href})")
            else:
                self._parts.append(label or href)
        elif label:
            self._parts.append(label)

    def close(self):
        super().close()
        self._flush_link()

    def get_text(self) -> str:
        raw = "".join(self._parts)
        lines = [re.sub(r"[ \t]+$", "", line) for line in raw.splitlines()]
        collapsed: list[str] = []
        prev_blank = False
        for line in lines:
            is_blank = not line.strip()
            if is_blank:
                if collapsed and not prev_blank:
                    collapsed.append("")
                prev_blank = True
            else:
                collapsed.append(line.strip() if not line.startswith("  ") else line)
                prev_blank = False
        while collapsed and not collapsed[-1].strip():
            collapsed.pop()
        return "\n".join(collapsed).strip()


def clean_teams_html_to_text(raw_content: str) -> str:
    """Làm sạch HTML của MS Teams thành văn bản gốc giữ cấu trúc dòng & link."""
    if not raw_content:
        return ""
    extractor = _TeamsHTMLTextExtractor()
    extractor.feed(html.unescape(raw_content) if "&lt;" in raw_content and "<" not in raw_content else raw_content)
    extractor.close()
    return extractor.get_text()


def is_system_call_message(text: str, messagetype: str = "") -> bool:
    """Nhận diện tin hệ thống / log cuộc gọi / khung video đang tải để loại bỏ."""
    mtype = (messagetype or "").lower().strip()
    if mtype and (
        mtype.startswith("event/")
        or mtype.startswith("threadactivity/")
        or mtype.startswith("control/")
    ):
        return True

    norm = re.sub(r"\s+", " ", (text or "").strip()).lower()
    if not norm:
        return True
    if any(re.search(pat, norm, re.IGNORECASE) for pat in CALL_LOG_PATTERNS):
        return True
    return any(re.search(pat, norm, re.IGNORECASE) for pat in MEDIA_PLACEHOLDER_PATTERNS)


def parse_iso_to_hcm(iso_str: str) -> Optional[datetime.datetime]:
    """Chuyển ISO UTC timestamp từ Teams về múi giờ Việt Nam (UTC+7)."""
    if not iso_str:
        return None
    try:
        norm = iso_str.strip().replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(norm)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(config.LOCAL_TZ)
    except Exception:
        return None


def _localize_hcm(dt_naive: datetime.datetime) -> datetime.datetime:
    if hasattr(config.LOCAL_TZ, "localize"):
        return config.LOCAL_TZ.localize(dt_naive)
    return dt_naive.replace(tzinfo=config.LOCAL_TZ)


def _extract_date_from_text(text: str, today_date: datetime.date) -> Optional[datetime.date]:
    lower = text.lower()
    if re.search(r"\bhôm\s*qua\b|\byesterday\b", lower):
        return today_date - datetime.timedelta(days=1)
    if re.search(r"\bhôm\s*nay\b|\btoday\b", lower):
        return today_date

    m_full_date = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", lower)
    if m_full_date:
        day = int(m_full_date.group(1))
        month = int(m_full_date.group(2))
        year_raw = m_full_date.group(3)
        year = int(year_raw) if year_raw else today_date.year
        if year < 100:
            year += 2000
        try:
            candidate = datetime.date(year, month, day)
            if not year_raw and candidate > today_date:
                candidate = datetime.date(year - 1, month, day)
            return candidate
        except ValueError:
            return None

    m_eng_md = re.search(
        r"\b(" + "|".join(ENGLISH_MONTHS.keys()) + r")\s+(\d{1,2})(?:,?\s*(\d{4}))?\b",
        lower,
    )
    if m_eng_md:
        month = ENGLISH_MONTHS[m_eng_md.group(1)]
        day = int(m_eng_md.group(2))
        year_raw = m_eng_md.group(3)
        year = int(year_raw) if year_raw else today_date.year
        try:
            candidate = datetime.date(year, month, day)
            if not year_raw and candidate > today_date:
                candidate = datetime.date(year - 1, month, day)
            return candidate
        except ValueError:
            return None

    for wd_label, wd_idx in VIETNAMESE_WEEKDAYS.items():
        if re.search(rf"\b{re.escape(wd_label)}\b", lower):
            diff = (today_date.weekday() - wd_idx) % 7
            if diff == 0:
                diff = 7
            return today_date - datetime.timedelta(days=diff)

    for wd_label, wd_idx in ENGLISH_WEEKDAYS.items():
        if re.search(rf"\b{wd_label}\b", lower):
            diff = (today_date.weekday() - wd_idx) % 7
            if diff == 0:
                diff = 7
            return today_date - datetime.timedelta(days=diff)

    return None


def parse_dom_datetime(header_text: str, now_hcm: Optional[datetime.datetime] = None) -> Optional[datetime.datetime]:
    """
    Phân tích thời gian từ DOM header/divider của Teams tiếng Việt & tiếng Anh:
    - 'Hôm qua 10:11 SA' / 'Yesterday 4:44 PM'
    - 'Hôm qua | 10:11 SA'
    - 'Thứ Năm 5:02 CH' / 'Saturday 10:11 AM'
    - '25/12/2026 16:44' / 'Dec 25 4:44 PM'
    """
    if not header_text:
        return None

    ref_now = now_hcm or config.get_hcm_now()
    today_date = ref_now.date()

    parts = [p.strip() for p in header_text.split("|") if p.strip()]
    target_date = _extract_date_from_text(parts[-1], today_date) if parts else None
    if not target_date:
        target_date = _extract_date_from_text(header_text, today_date)
    if not target_date:
        return None

    time_source = parts[-1] if parts else header_text
    if not re.search(r"\b\d{1,2}:\d{2}\b", time_source):
        time_source = header_text

    hour, minute = 0, 0
    m_time = re.search(r"\b(\d{1,2}):(\d{2})\s*(SA|CH|AM|PM)?\b", time_source, re.IGNORECASE)
    if m_time:
        hour = int(m_time.group(1))
        minute = int(m_time.group(2))
        ampm = (m_time.group(3) or "").upper()
        if ampm in ("CH", "PM") and hour < 12:
            hour += 12
        elif ampm in ("SA", "AM") and hour == 12:
            hour = 0

    return _localize_hcm(datetime.datetime.combine(target_date, datetime.time(hour, minute)))


def pick_yesterday_messages(
    raw_messages: list[dict],
) -> tuple[list[dict], str]:
    """
    Lọc toàn bộ tin nhắn văn bản phát sinh trong ngày hôm qua (00:00 - 23:59 UTC+7).
    """
    start_vn, end_vn = config.get_hcm_yesterday_range()
    yesterday_str = start_vn.strftime("%d/%m/%Y")
    print(
        f"🕒 Khung thời gian lọc ngày hôm qua (UTC+7): "
        f"{start_vn.strftime('%d/%m/%Y %H:%M:%S')} -> {end_vn.strftime('%d/%m/%Y %H:%M:%S')}"
    )

    now_hcm = start_vn + datetime.timedelta(days=1)
    collected: list[dict] = []
    seen_keys: set[tuple] = set()

    for msg in raw_messages:
        messagetype = msg.get("messagetype", "")
        msg_time_vn = parse_iso_to_hcm(msg.get("timestamp_iso", ""))
        if not msg_time_vn:
            msg_time_vn = parse_dom_datetime(msg.get("header_text", ""), now_hcm=now_hcm)

        if not msg_time_vn or not (start_vn <= msg_time_vn <= end_vn):
            continue

        cleaned_text = clean_teams_html_to_text(msg.get("content", ""))
        if not cleaned_text or is_system_call_message(cleaned_text, messagetype=messagetype):
            continue

        sender = re.sub(r"\s+", " ", (msg.get("sender") or "").strip()) or "(Không rõ người gửi)"
        msg_id = (msg.get("id") or "").strip()
        sig = re.sub(r"\s+", " ", cleaned_text).strip().lower()[:120]
        dedup_key = ("id", msg_id) if msg_id else (
            "sig",
            msg_time_vn.strftime("%Y-%m-%d %H:%M"),
            sender.lower(),
            sig,
        )
        sig_key = ("sig", msg_time_vn.strftime("%Y-%m-%d %H:%M"), sig)
        if dedup_key in seen_keys or sig_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        seen_keys.add(sig_key)

        collected.append({
            "date_str": msg_time_vn.strftime("%d/%m/%Y"),
            "time_str": msg_time_vn.strftime("%H:%M:%S"),
            "sender": sender,
            "content": cleaned_text,
            "dt": msg_time_vn,
        })

    collected.sort(key=lambda item: item["dt"])
    return collected, yesterday_str