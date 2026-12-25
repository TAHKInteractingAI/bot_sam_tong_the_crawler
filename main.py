"""
Entrypoint chạy bot SAM crawl tin nhắn 'Tổng thể' từ MS Teams về Google Sheet Report Leader.
"""
import argparse
import gc
from src.reporter import run_crawl_tong_the

# Vô hiệu hóa garbage collection tự động để tránh conflict với undetected_chromedriver
gc.disable()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="SAM Bot crawl tin nhắn Tổng thể ngày hôm qua từ MS Teams về Google Sheet"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Chạy thử: đăng nhập Teams, mở nhóm, crawl & lọc tin nhưng KHÔNG clear/ghi vào Sheet.",
    )
    args = parser.parse_args()
    run_crawl_tong_the(dry_run=args.dry_run)