# SAM Bot — Teams to Google Sheets

Bot tự động lấy tin nhắn báo cáo **Tổng thể** từ Microsoft Teams, lọc báo cáo của ngày hôm qua theo giờ Việt Nam (UTC+7), rồi ghi nội dung vào cột A của một Google Sheet. Bot có thể chạy thủ công hoặc theo lịch GitHub Actions.

> Project không chứa thông tin đăng nhập hay mặc định tên chat/ID bảng tính. Hãy tự cấu hình các giá trị này bằng biến môi trường hoặc GitHub Actions Secrets trước khi chạy.

## Tính năng

- Đăng nhập Microsoft Teams Web bằng session được cấu hình sẵn.
- Mở chat do người dùng cấu hình và thu thập tin nhắn bằng hook mạng của trình duyệt, có fallback đọc DOM.
- Nhận diện tin **Tổng thể**, chỉ chọn tin trong ngày hôm qua theo múi giờ `Asia/Ho_Chi_Minh`; nếu có nhiều tin hợp lệ thì lấy tin mới nhất.
- Ghi từng dòng báo cáo vào cột A của tab cấu hình trong Google Sheets. Chỉ clear cột A khi tìm thấy báo cáo hợp lệ; nếu không tìm thấy, dữ liệu cũ được giữ nguyên.
- Chế độ `--dry-run` kiểm tra quá trình crawl/lọc mà không sửa Google Sheet.
- GitHub Actions được cấu hình chạy hằng ngày lúc 08:15 giờ Việt Nam (cron UTC có thể bị GitHub trì hoãn).

## Cách hoạt động

1. Mở Microsoft Teams Web bằng Chrome/Brave ở chế độ headless.
2. Nạp cookie và local storage từ `TEAMS_SESSION`.
3. Mở chat đã cấu hình, thu thập tin nhắn rồi lọc báo cáo Tổng thể của ngày hôm qua.
4. Nếu tìm thấy báo cáo và không chạy dry-run, xác thực Google service account, clear cột A và ghi báo cáo vào tab đích.

## Yêu cầu

- Python 3.11 trở lên.
- Google Chrome hoặc Brave tương thích với `undetected-chromedriver`.
- Tài khoản Teams được phép truy cập chat nguồn.
- Google service account có quyền **Editor** trên bảng tính đích và Google Sheets API đã bật trong Google Cloud.
- Một session Teams còn hiệu lực. Session hết hạn cần được tạo/cập nhật lại.

## Cài đặt và chạy cục bộ

```bash
git clone https://github.com/TAHKInteractingAI/bot_sam_tong_the_crawler.git
cd bot_sam_tong_the_crawler
python -m venv .venv
```

Kích hoạt môi trường ảo:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Cài dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Tạo file `.env` từ `.env.example`, rồi điền cấu hình của bạn:

```dotenv
TEAMS_CHAT=Ten_chat_Teams_cua_ban
SPREADSHEET_ID=ID_bang_tinh_Google
REPORT_SHEET_NAME=tổng thể
GOOGLE_CREDENTIALS=GOOGLE_CREDENTIALS.json
TEAMS_SESSION=Chuoi_session_da_ma_hoa
HEADLESS=true
```

Đặt file JSON service account tại `GOOGLE_CREDENTIALS.json` (hoặc chỉnh `GOOGLE_CREDENTIALS` thành đường dẫn file khác). Chia sẻ bảng tính với địa chỉ `client_email` trong file service account, cấp quyền Editor.

`TEAMS_SESSION` là JSON session đã được nén bằng zlib rồi mã hóa Base64. JSON sau khi giải mã cần có cấu trúc tương tự:

```json
{
  "cookies": [],
  "localStorage": {}
}
```

Session chứa thông tin xác thực Teams. Chỉ tạo session cho tài khoản bạn được phép sử dụng; không commit session, cookie, file service account hoặc `.env` lên Git.

Chạy thử trước — lệnh này không ghi vào Google Sheets:

```bash
python main.py --dry-run
```

Khi đã xác nhận đúng báo cáo, chạy thật:

```bash
python main.py
```

## Cấu hình

| Biến | Bắt buộc | Mô tả |
| --- | --- | --- |
| `TEAMS_CHAT` | Có | Tên chat/nhóm Teams cần đọc. |
| `SPREADSHEET_ID` | Có | ID trong URL bảng tính Google Sheets đích. |
| `TEAMS_SESSION` | Có, trừ khi dùng file `teams_session.txt` | Session Teams đã nén zlib và mã hóa Base64. |
| `GOOGLE_CREDENTIALS` | Có, trừ khi dùng Application Default Credentials | Đường dẫn file service account hoặc nội dung JSON service account. |
| `REPORT_SHEET_NAME` | Không | Tên tab đích; mặc định `tổng thể`. |
| `HEADLESS` | Không | Mặc định `true`; đặt `false` để mở cửa sổ trình duyệt khi gỡ lỗi cục bộ. |
| `BROWSER_EXECUTABLE_PATH` | Không | Đường dẫn Chrome/Brave nếu không tự phát hiện được. |
| `PROXY_URL` | Không | Proxy trình duyệt nếu môi trường của bạn yêu cầu. |

`GOOGLE_CREDENTIALS` cũng nhận JSON service account trực tiếp. Trong môi trường CI, nên lưu JSON và session dưới dạng secrets thay vì ghi vào file được commit.

## GitHub Actions

Workflow tại `.github/workflows/main.yml` chạy tự động mỗi ngày theo cron `15 1 * * *` (08:15 UTC+7). GitHub Actions Secrets cần khai báo trong **Settings → Secrets and variables → Actions**:

| Secret | Giá trị |
| --- | --- |
| `GOOGLE_CREDENTIALS` | Toàn bộ nội dung JSON của Google service account. |
| `TEAMS_SESSION` | Session Teams đã nén zlib và mã hóa Base64. |
| `SPREADSHEET_ID` | ID bảng tính đích. |
| `TEAMS_CHAT` | Tên chat/nhóm Teams nguồn. |

Chạy thủ công tại **Actions → SAM Bot - Crawl Tong The Report → Run workflow**. Mặc định `dry_run` bật để chỉ kiểm tra, không ghi Sheet. Tắt `dry_run` chỉ khi muốn chạy thật. Lịch cron của GitHub Actions không đảm bảo bắt đầu chính xác từng phút.

## Kiểm thử

```bash
python -m unittest -v test_parser
```

Các bài kiểm thử hiện có tập trung vào nhận diện báo cáo, loại bỏ tin nhắn không liên quan và lọc ngày theo giờ Việt Nam. Chúng không đăng nhập Teams hoặc ghi dữ liệu lên Google Sheets.

## Bảo mật và quyền riêng tư

- Không đưa credentials, cookie/session Teams, `.env` hoặc ảnh chụp màn hình có dữ liệu nhạy cảm vào commit.
- `.gitignore` loại trừ các file credentials thông dụng, `teams_session.txt`, `.env` và ảnh PNG. Kiểm tra `git status` trước khi commit.
- Nếu bí mật từng bị commit hoặc chia sẻ, xóa khỏi lịch sử repo không đủ: thu hồi/đổi service account key và đăng xuất/đổi mới session Teams.
- Bot có quyền ghi trên bảng tính; khi chạy thật, nó thay thế **toàn bộ giá trị cột A** của tab đích nhưng giữ nguyên các cột khác và định dạng ô.
- Việc đọc Teams phụ thuộc giao diện và endpoint nội bộ có thể thay đổi; session cũng có thể hết hạn. Kiểm tra log và cập nhật session khi workflow thất bại.

## Cấu trúc dự án

```text
.
├── .github/workflows/main.yml  # Lịch chạy GitHub Actions
├── main.py                     # Entrypoint, hỗ trợ --dry-run
├── requirements.txt            # Python dependencies
├── src/
│   ├── browser.py              # Khởi tạo Chrome/Brave và hook fetch
│   ├── composer/               # Làm sạch, nhận diện, lọc tin nhắn
│   ├── config.py               # Múi giờ và cấu hình
│   ├── reporter.py             # Điều phối crawl và cập nhật báo cáo
│   ├── sheets.py               # Google Sheets API
│   └── teams.py                # Đăng nhập, mở chat và crawl Teams
└── test_parser.py              # Kiểm thử parser/lọc ngày
```
