import datetime
import unittest
from unittest.mock import patch

from src.config import LOCAL_TZ
from src.composer import (
    clean_teams_html_to_text,
    is_system_call_message,
    parse_dom_datetime,
    pick_yesterday_messages,
)
from src.sheets import merge_rows_newest_date_first


def _vn_dt(year, month, day, hour, minute, second=0):
    dt = datetime.datetime(year, month, day, hour, minute, second)
    if hasattr(LOCAL_TZ, "localize"):
        return LOCAL_TZ.localize(dt)
    return dt.replace(tzinfo=LOCAL_TZ)


class TestCrawlTongTheParser(unittest.TestCase):
    def test_clean_html_preserves_case_links_and_nested_lists(self):
        html_msg = """
        <p><b>TỔNG THỂ:</b></p>
        <ul>
          <li>OK Tire Burnaby
            <ul>
              <li>Địa chỉ: 6081 Hastings</li>
            </ul>
          </li>
        </ul>
        <p>profile: <a href="https://docs.google.com/document/d/123">sửa xe Toyota Venza - Google Docs</a></p>
        """
        text = clean_teams_html_to_text(html_msg)
        self.assertIn("TỔNG THỂ:", text)
        self.assertIn("- OK Tire Burnaby", text)
        self.assertIn("  - Địa chỉ: 6081 Hastings", text)
        self.assertIn("sửa xe Toyota Venza - Google Docs (https://docs.google.com/document/d/123)", text)

    def test_ignore_media_placeholders_and_call_logs_but_keep_mixed_image_text(self):
        fake_now = _vn_dt(2026, 12, 26, 7, 25, 0)
        with patch("src.config.get_hcm_now", return_value=fake_now):
            msgs = [
                {
                    "id": "1",
                    "messagetype": "richtext/html",
                    "sender": "Akari Area",
                    "timestamp_iso": "2026-12-25T09:44:19Z",
                    "content": "<p>Loading... 2026-12-24 16-55-21.mp4</p>",
                },
                {
                    "id": "2",
                    "messagetype": "event/call",
                    "sender": "Hệ thống",
                    "timestamp_iso": "2026-12-25T10:01:00Z",
                    "content": "<p>Đã kết thúc cuộc gọi 1 phút 3 giây</p>",
                },
                {
                    "id": "3",
                    "messagetype": "richtext/html",
                    "sender": "Akari Area",
                    "timestamp_iso": "2026-12-25T09:45:00Z",
                    "content": '<img src="https://asm.skype.com/img.png"><p>Chốt OK Tire</p>',
                },
                {
                    "id": "4",
                    "messagetype": "richtext/html",
                    "sender": "Satakunta SAM",
                    "timestamp_iso": "2026-12-25T02:00:00Z",
                    "content": "<p>Kiểm tra lại các case US</p>",
                },
                {
                    "id": "5",
                    "messagetype": "richtext/html",
                    "sender": "Satakunta SAM",
                    "timestamp_iso": "2026-12-25T18:00:00Z",  # 26/12 01:00 VN
                    "content": "<p>Tin hôm nay</p>",
                },
            ]

            records, date_str = pick_yesterday_messages(msgs)
            self.assertEqual(date_str, "25/12/2026")
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["sender"], "Satakunta SAM")
            self.assertEqual(records[0]["content"], "Kiểm tra lại các case US")
            self.assertEqual(records[1]["sender"], "Akari Area")
            self.assertEqual(records[1]["content"], "Chốt OK Tire")

    def test_strict_yesterday_excludes_two_days_ago(self):
        fake_now = _vn_dt(2026, 12, 28, 8, 30, 0)
        with patch("src.config.get_hcm_now", return_value=fake_now):
            msgs = [
                {
                    "id": "8",
                    "messagetype": "richtext/html",
                    "sender": "Bot SAM",
                    "timestamp_iso": "2026-12-26T03:11:27.720Z",  # 26/12 10:11 VN
                    "content": "<p>TỔNG THỂ:</p>",
                }
            ]
            records, date_str = pick_yesterday_messages(msgs)
            self.assertEqual(date_str, "27/12/2026")
            self.assertEqual(records, [])

    def test_dom_fallback_vietnamese_and_english_dates(self):
        fake_now = _vn_dt(2026, 12, 28, 8, 30, 0)
        dt_vn = parse_dom_datetime("Hôm qua 4:44 CH", now_hcm=fake_now)
        dt_en_yest = parse_dom_datetime("Yesterday 10:11 AM", now_hcm=fake_now)
        dt_en_sat = parse_dom_datetime("Saturday 10:11 AM", now_hcm=fake_now)
        self.assertEqual(dt_vn.strftime("%d/%m/%Y %H:%M"), "27/12/2026 16:44")
        self.assertEqual(dt_en_yest.strftime("%d/%m/%Y %H:%M"), "27/12/2026 10:11")
        self.assertEqual(dt_en_sat.strftime("%d/%m/%Y %H:%M"), "26/12/2026 10:11")

    def test_is_system_call_message_and_media_placeholder(self):
        self.assertTrue(is_system_call_message("Đã bắt đầu cuộc gọi"))
        self.assertTrue(is_system_call_message("Đã kết thúc cuộc gọi 6 phút 19 giây"))
        self.assertTrue(is_system_call_message("Loading... 2026-12-24 16-55-21.mp4"))
        self.assertFalse(is_system_call_message("Đã gọi điện hỏi OK Tire"))

    def test_merge_rows_newest_date_first_and_no_duplicates(self):
        existing = [
            ["24/12/2026", "17:02:00", "Satakunta SAM", "OK Tire Kingsway"],
            ["25/12/2026", "16:44:00", "Akari Area", "Bản cũ cần thay thế"],
            ["23/12/2026", "10:53:00", "Satakunta SAM", "Tổng thể:"],
        ]
        new_records = [
            {
                "date_str": "25/12/2026",
                "time_str": "16:44:00",
                "sender": "Akari Area",
                "content": "HTP Auto Repair",
            },
            {
                "date_str": "25/12/2026",
                "time_str": "16:50:00",
                "sender": "Akari Area",
                "content": "Chốt OK Tire",
            },
        ]
        merged = merge_rows_newest_date_first(existing, new_records, "25/12/2026")
        self.assertEqual([r[0] for r in merged], [
            "25/12/2026",
            "25/12/2026",
            "24/12/2026",
            "23/12/2026",
        ])
        self.assertEqual(merged[0][3], "HTP Auto Repair")
        self.assertEqual(merged[1][3], "Chốt OK Tire")


if __name__ == "__main__":
    unittest.main()