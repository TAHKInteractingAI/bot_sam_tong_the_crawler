import os
import json
import datetime
from typing import List, Dict, Any, Optional
import gspread
from google.auth import default
from google.oauth2.service_account import Credentials
from .config import (
    SCOPES,
    SPREADSHEET_ID,
    REPORT_SHEET_NAME,
)

HEADERS = ["Ngày", "Giờ gửi", "Người gửi", "Nội dung"]


def get_gspread_client(credentials_path="GOOGLE_CREDENTIALS.json") -> gspread.Client:
    env_cred = (
        os.getenv("GOOGLE_CREDENTIALS")
        or os.getenv("GCP_SA_KEY")
        or os.getenv("GCP_CREDENTIALS_JSON")
    )
    if env_cred:
        clean_cred = env_cred.strip()
        if clean_cred.startswith("{"):
            info = json.loads(clean_cred)
            creds = Credentials.from_service_account_info(info, scopes=SCOPES)
            print("✅ Đã nạp Google credentials từ biến môi trường.")
            return gspread.authorize(creds)
        if os.path.exists(clean_cred):
            creds = Credentials.from_service_account_file(clean_cred, scopes=SCOPES)
            print(f"✅ Đã nạp Google credentials từ file: {clean_cred}")
            return gspread.authorize(creds)

    possible_paths = [
        credentials_path,
        "GOOGLE_CREDENTIALS.json",
        "service_account.json",
        "gcp-credentials.json",
        "credentials.json",
        os.path.join(os.path.dirname(__file__), "..", credentials_path),
    ]
    for path in possible_paths:
        if path and os.path.exists(path):
            creds = Credentials.from_service_account_file(path, scopes=SCOPES)
            print(f"✅ Đã nạp Google credentials từ file: {path}")
            return gspread.authorize(creds)

    try:
        creds, _ = default()
        return gspread.authorize(creds)
    except Exception as e:
        raise FileNotFoundError(
            "Không thể kết nối Google Sheets API. Vui lòng thiết lập GOOGLE_CREDENTIALS."
        ) from e


def _parse_date_key(date_str: str) -> datetime.date:
    try:
        return datetime.datetime.strptime(date_str.strip(), "%d/%m/%Y").date()
    except Exception:
        return datetime.date.min


def merge_rows_newest_date_first(
    existing_rows: List[List[str]],
    new_records: List[Dict[str, Any]],
    target_date_str: str,
) -> List[List[str]]:
    """
    Gộp dữ liệu mới của ngày hôm qua với dữ liệu các ngày cũ đã có trên Sheet:
    - Chống trùng nếu ngày target_date_str đã được ghi trước đó (thay thế khối ngày đó).
    - Sắp xếp khối NGÀY MỚI NHẤT ở trên cùng; trong cùng 1 ngày giữ thứ tự giờ gửi tăng dần.
    """
    new_rows = [
        [r["date_str"], r["time_str"], r["sender"], r["content"]]
        for r in new_records
    ]

    kept_old_rows = []
    for row in existing_rows:
        padded = (row + ["", "", "", ""])[:4]
        if not any(cell.strip() for cell in padded):
            continue
        if padded[0].strip() == target_date_str.strip():
            continue
        kept_old_rows.append(padded)

    combined = new_rows + kept_old_rows
    # Giữ ổn định thứ tự trong từng ngày, nhưng các nhóm ngày luôn xếp mới nhất lên trên
    grouped: dict[datetime.date, list[list[str]]] = {}
    for row in combined:
        dkey = _parse_date_key(row[0])
        grouped.setdefault(dkey, []).append(row)

    ordered_rows: list[list[str]] = []
    for dkey in sorted(grouped.keys(), reverse=True):
        ordered_rows.extend(grouped[dkey])
    return ordered_rows


def _apply_sheet_formatting(spreadsheet: gspread.Spreadsheet, worksheet: gspread.Worksheet, total_rows: int):
    sheet_id = worksheet.id
    requests = [
        {
            "updateSheetProperties": {
                "properties": {
                    "sheetId": sheet_id,
                    "gridProperties": {"frozenRowCount": 1},
                },
                "fields": "gridProperties.frozenRowCount",
            }
        },
        {
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 0,
                    "endRowIndex": 1,
                    "startColumnIndex": 0,
                    "endColumnIndex": 4,
                },
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": {"red": 0.90, "green": 0.94, "blue": 0.98},
                        "textFormat": {"bold": True},
                        "verticalAlignment": "MIDDLE",
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat,verticalAlignment)",
            }
        },
        {
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": 1,
                    "endRowIndex": max(2, total_rows),
                    "startColumnIndex": 0,
                    "endColumnIndex": 4,
                },
                "cell": {
                    "userEnteredFormat": {
                        "wrapStrategy": "WRAP",
                        "verticalAlignment": "TOP",
                    }
                },
                "fields": "userEnteredFormat(wrapStrategy,verticalAlignment)",
            }
        },
    ]

    widths = [110, 95, 190, 760]
    for idx, px in enumerate(widths):
        requests.append(
            {
                "updateDimensionProperties": {
                    "range": {
                        "sheetId": sheet_id,
                        "dimension": "COLUMNS",
                        "startIndex": idx,
                        "endIndex": idx + 1,
                    },
                    "properties": {"pixelSize": px},
                    "fields": "pixelSize",
                }
            }
        )

    spreadsheet.batch_update({"requests": requests})


def upsert_yesterday_messages(
    records: List[Dict[str, Any]],
    target_date_str: str,
    spreadsheet_id: Optional[str] = None,
):
    """
    Ghi các tin nhắn ngày hôm qua vào tab mới (mặc định 'crawl tổng thể'),
    sắp xếp ngày mới nhất lên trên cùng ngay dưới dòng tiêu đề.
    """
    if not records:
        print("⚠️ Không có tin nhắn hợp lệ -> Bỏ qua ghi Sheet.")
        return

    sheet_id = (spreadsheet_id or SPREADSHEET_ID or "").strip()
    if not sheet_id:
        raise ValueError(
            "Không tìm thấy SPREADSHEET_ID. Vui lòng cấu hình secret hoặc biến môi trường."
        )

    client = get_gspread_client()
    spreadsheet = client.open_by_key(sheet_id)
    print(f"✅ Đã mở bảng tính: {spreadsheet.title} (ID: {sheet_id})")

    worksheet = None
    for ws in spreadsheet.worksheets():
        if ws.title.strip().lower() == REPORT_SHEET_NAME.strip().lower():
            worksheet = ws
            break

    if not worksheet:
        worksheet = spreadsheet.add_worksheet(title=REPORT_SHEET_NAME, rows=1000, cols=6)
        print(f"🆕 Đã tự tạo sheet mới: '{worksheet.title}'")

    existing_values = worksheet.get_all_values()
    if existing_values and [c.strip() for c in existing_values[0][:4]] == HEADERS:
        existing_data = existing_values[1:]
    else:
        existing_data = existing_values

    merged_rows = merge_rows_newest_date_first(existing_data, records, target_date_str)
    all_rows = [HEADERS] + merged_rows

    if len(all_rows) > worksheet.row_count:
        worksheet.resize(rows=len(all_rows) + 200)

    worksheet.batch_clear(["A:D"])
    worksheet.update(values=all_rows, range_name="A1")
    _apply_sheet_formatting(spreadsheet, worksheet, len(all_rows))
    print(
        f"✅ Đã ghi {len(records)} tin nhắn ngày {target_date_str} lên đầu tab '{worksheet.title}' "
        f"(tổng {len(merged_rows)} dòng dữ liệu)."
    )