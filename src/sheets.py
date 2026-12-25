import os
import json
from typing import List, Optional
import gspread
from google.auth import default
from google.oauth2.service_account import Credentials
from .config import (
    SCOPES,
    SPREADSHEET_ID,
    REPORT_SHEET_NAME,
)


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


def overwrite_overall_column_a(lines: List[str], spreadsheet_id: Optional[str] = None):
    """
    Chỉ chạy khi đã có tin Tổng thể hợp lệ:
    Tự động clear giá trị cột A (giữ nguyên font/format & các cột khác) rồi ghi đè từ A1.
    """
    if not lines:
        print("⚠️ Không có dữ liệu hợp lệ -> Bỏ qua clear & ghi Sheet.")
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
        raise ValueError(
            f"Không tìm thấy sheet '{REPORT_SHEET_NAME}'. "
            f"Các sheet hiện có: {[w.title for w in spreadsheet.worksheets()]}"
        )

    worksheet.batch_clear(["A:A"])
    worksheet.update(values=[[line] for line in lines], range_name="A1")
    print(f"✅ Đã tự động clear cột A và ghi đè {len(lines)} dòng vào tab '{worksheet.title}'.")