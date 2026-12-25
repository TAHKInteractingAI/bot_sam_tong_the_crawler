import datetime
import unittest
from unittest.mock import patch

from src.config import LOCAL_TZ
from src.composer import (
    clean_teams_html_to_lines,
    is_tong_the_message,
    pick_yesterday_tong_the,
)


def _vn_dt(year, month, day, hour, minute, second=0):
    dt = datetime.datetime(year, month, day, hour, minute, second)
    if hasattr(LOCAL_TZ, "localize"):
        return LOCAL_TZ.localize(dt)
    return dt.replace(tzinfo=LOCAL_TZ)


class TestTongTheParser(unittest.TestCase):
    def test_real_sample_1(self):
        html_msg = """
        <p>Tổng thể:</p>
        <p>+ NIW:</p>
        <p>+ 80% base:</p>
        <p>Nộp job, gửi willing job, gửi email ML ( Ray làm)</p>
        <p>Job office case Wellington Altus ko thấy họ gọi thì đã email hỏi lại họ</p>
        <p>+ Tài chính: chưa thấy Bảo trả lời,</p>
        <p>Thay nhớt, background check không thấy họ trả lời</p>
        """
        lines = clean_teams_html_to_lines(html_msg)
        self.assertTrue(is_tong_the_message(lines))
        self.assertEqual(lines[0], "Tổng thể:")

    def test_real_sample_2_with_typo(self):
        html_msg = """
        <div>TỔNG THỂ:</div>
        <div>+ NIW: ko có update</div>
        <div>+ 10% business:</div>
        <div>+ Thay nhớt: không thấy họ trả lời</div>
        <div>+ backgroud check thì cũng không thấy họ trả lời lại</div>
        """
        lines = clean_teams_html_to_lines(html_msg)
        self.assertTrue(is_tong_the_message(lines))

    def test_reject_ray_chat_trap(self):
        trap = """
        <p>Display Name Tự mỗi staff/TtsVLK Leader nắm hết tổng thể, KHÔNG nghĩ đến việc đợi...</p>
        <p>Canada, Niw &amp; 24/7 Livestreams...</p>
        """
        lines = clean_teams_html_to_lines(trap)
        self.assertFalse(is_tong_the_message(lines))

    def test_utc_to_hcm_yesterday_filtering(self):
        # Giả lập hiện tại là 23/12/2026 08:15 giờ VN
        fake_now = _vn_dt(2026, 12, 23, 8, 15, 0)
        with patch("src.config.get_hcm_now", return_value=fake_now):
            msgs = [
                # 22/12 21:26 giờ VN = 22/12 14:26 UTC -> HỢP LỆ (hôm qua)
                {
                    "timestamp_iso": "2026-12-22T14:26:00Z",
                    "content": "<p>TỔNG THỂ:</p><p>+ NIW: ok</p>",
                },
                # 23/12 01:00 giờ VN = 22/12 18:00 UTC -> CỦA HÔM NAY (bị loại)
                {
                    "timestamp_iso": "2026-12-22T18:00:00Z",
                    "content": "<p>TỔNG THỂ:</p><p>+ NIW: hom nay</p>",
                },
            ]
            lines, dt_vn = pick_yesterday_tong_the(msgs)
            self.assertIsNotNone(lines)
            self.assertEqual(lines[1], "+ NIW: ok")
            self.assertEqual(dt_vn.day, 22)

    def test_dom_fallback_yesterday_divider(self):
        fake_now = _vn_dt(2026, 12, 23, 8, 15, 0)
        with patch("src.config.get_hcm_now", return_value=fake_now):
            msgs = [
                {
                    "timestamp_iso": "",
                    "header_text": "Hôm qua Satakunta SAM 9:26 CH",
                    "content": "<p>Tổng thể:</p><p>+ NIW: dom ok</p>",
                },
                {
                    "timestamp_iso": "",
                    "header_text": "Hôm nay Satakunta SAM 8:00 SA",
                    "content": "<p>Tổng thể:</p><p>+ NIW: hom nay bo qua</p>",
                },
            ]
            lines, dt_vn = pick_yesterday_tong_the(msgs)
            self.assertIsNotNone(lines)
            self.assertEqual(lines[1], "+ NIW: dom ok")
            self.assertEqual(dt_vn.hour, 21)
            self.assertEqual(dt_vn.minute, 26)


if __name__ == "__main__":
    unittest.main()