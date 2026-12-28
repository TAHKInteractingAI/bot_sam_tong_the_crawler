import os
import datetime

try:
    import pytz
    LOCAL_TZ = pytz.timezone("Asia/Ho_Chi_Minh")
except ImportError:
    LOCAL_TZ = datetime.timezone(datetime.timedelta(hours=7))

try:
    from dotenv import load_dotenv, find_dotenv
    load_dotenv(find_dotenv())
except ImportError:
    pass


def get_hcm_now() -> datetime.datetime:
    """Trả về thời gian hiện tại theo múi giờ Hồ Chí Minh (UTC+7)."""
    return datetime.datetime.now(datetime.timezone.utc).astimezone(LOCAL_TZ)


def get_hcm_yesterday_range() -> tuple[datetime.datetime, datetime.datetime]:
    """Trả về (00:00:00, 23:59:59.999999) của ngày hôm qua theo giờ VN (UTC+7)."""
    now_hcm = get_hcm_now()
    yesterday_date = (now_hcm - datetime.timedelta(days=1)).date()
    start_dt = datetime.datetime.combine(yesterday_date, datetime.time.min)
    end_dt = datetime.datetime.combine(yesterday_date, datetime.time.max)
    if hasattr(LOCAL_TZ, "localize"):
        return LOCAL_TZ.localize(start_dt), LOCAL_TZ.localize(end_dt)
    return start_dt.replace(tzinfo=LOCAL_TZ), end_dt.replace(tzinfo=LOCAL_TZ)


TEAMS_CHAT = os.getenv("TEAMS_CHAT", "")

SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "")
# Mặc định ghi qua sheet mới để không xung đột với tab 'tổng thể' của bot 10h10
REPORT_SHEET_NAME = os.getenv("REPORT_SHEET_NAME", "crawl tổng thể")

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
]