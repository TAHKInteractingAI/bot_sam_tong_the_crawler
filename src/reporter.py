import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import get_hcm_now, TEAMS_CHAT, SPREADSHEET_ID, REPORT_SHEET_NAME
from src.teams import login, open_chat, crawl_messages
from src.composer import pick_yesterday_messages
from src.sheets import upsert_yesterday_messages


def run_crawl_tong_the(dry_run: bool = False):
    missing_config = [
        name for name, value in (
            ("TEAMS_CHAT", TEAMS_CHAT),
            ("SPREADSHEET_ID", SPREADSHEET_ID),
        )
        if not value.strip()
    ]
    if missing_config:
        raise ValueError(
            "Thiếu cấu hình bắt buộc: "
            + ", ".join(missing_config)
            + ". Hãy đặt các biến môi trường hoặc cấu hình trong file .env."
        )

    now_hcm = get_hcm_now()
    print("=" * 70)
    print("🚀 BẮT ĐẦU CHẠY BOT SAM CRAWL TIN NHẮN NHÓM TỔNG THỂ -> GOOGLE SHEET")
    print(f" - Giờ Việt Nam (HCM) : {now_hcm.strftime('%Y-%m-%d %H:%M:%S %Z%z')}")
    print(f" - Nhóm Teams nguồn   : {TEAMS_CHAT}")
    print(f" - Spreadsheet đích   : {SPREADSHEET_ID}")
    print(f" - Tab đích           : {REPORT_SHEET_NAME}")
    print(f" - Chế độ             : {'DRY-RUN (chỉ kiểm tra)' if dry_run else 'GHI NỐI TIẾP (MỚI NHẤT Ở TRÊN)'}")
    print("=" * 70)

    print("\n[Bước 1/3] Đang đăng nhập MS Teams tài khoản bot SAM...")
    driver = None
    for attempt in range(1, 4):
        print(f"👉 Thử đăng nhập lần {attempt}/3...")
        driver = login()
        if driver:
            break
        time.sleep(3)

    if not driver:
        print("❌ Đăng nhập Teams thất bại sau 3 lần thử!")
        sys.exit(1)

    try:
        print(f"\n[Bước 2/3] Đang mở nhóm '{TEAMS_CHAT}' và crawl tin nhắn...")
        chat_opened = False
        for attempt in range(1, 4):
            print(f"👉 Thử mở nhóm lần {attempt}/3...")
            if open_chat(driver, TEAMS_CHAT):
                chat_opened = True
                break
            time.sleep(3)

        if not chat_opened:
            raise RuntimeError(f"Không thể mở nhóm '{TEAMS_CHAT}' sau 3 lần thử!")

        raw_messages = crawl_messages(driver)
    finally:
        try:
            driver.quit()
            print("🔒 Đã đóng trình duyệt Chrome.")
        except Exception:
            pass

    print("\n[Bước 3/3] Đang lọc tin nhắn ngày hôm qua & cập nhật Sheet...")
    records, target_date_str = pick_yesterday_messages(raw_messages)

    if not records:
        print(f"ℹ️ Ngày hôm qua ({target_date_str}) không có tin nhắn nào -> Giữ nguyên Sheet.")
        return

    print(f"\n📦 Tìm thấy {len(records)} tin nhắn ngày {target_date_str}:")
    for idx, rec in enumerate(records, start=1):
        preview = rec["content"].replace("\n", " | ")[:120]
        print(f"  {idx}. [{rec['date_str']} {rec['time_str']}] {rec['sender']}: {preview}")

    if dry_run:
        print("\n✅ [DRY-RUN] Đã lọc thành công, bỏ qua bước ghi Google Sheet.")
        return

    upsert_yesterday_messages(records, target_date_str)