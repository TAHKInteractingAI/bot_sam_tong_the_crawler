# SAM Bot - Teams to Google Sheets

Bot tự động đọc tin nhắn trong Microsoft Teams từ một cuộc trò chuyện được cấu hình, lọc các tin hợp lệ phát sinh trong **ngày hôm qua theo giờ Việt Nam (UTC+7)** và cập nhật dữ liệu vào Google Sheets.

Bot hỗ trợ chạy thủ công bằng dòng lệnh hoặc chạy trong GitHub Actions. Chế độ `--dry-run` cho phép kiểm tra đăng nhập, thu thập và lọc dữ liệu mà không thay đổi Google Sheet.

> Dự án không chứa cấu hình bí mật mặc định. Hãy tự thiết lập Teams chat, Spreadsheet ID, Teams session và Google service account trước khi chạy.

## Tính năng

- Đăng nhập Microsoft Teams Web bằng session được nén và mã hóa.
- Mở cuộc trò chuyện Teams theo tên được cấu hình trong `TEAMS_CHAT`.
- Thu thập tin nhắn qua phản hồi mạng của Teams, kèm cơ chế đọc DOM dự phòng.
- Lọc tin nhắn trong khoảng `00:00:00 - 23:59:59.999999` của ngày hôm qua theo múi giờ `Asia/Ho_Chi_Minh`.
- Loại bỏ tin hệ thống, tin cuộc gọi, tin media placeholder và bản ghi trùng.
- Cập nhật tab Google Sheets theo 4 cột:
  `Ngày | Giờ gửi | Người gửi | Nội dung`
- Thay thế dữ liệu của ngày hôm qua nếu ngày đó đã từng được ghi trước đó.
- Sắp xếp các ngày theo thứ tự mới nhất lên trên; tin trong cùng ngày được sắp xếp theo giờ tăng dần.
- Giữ nguyên dữ liệu cũ ở các ngày khác và không ghi Sheet khi không tìm thấy tin hợp lệ.

## Cách hoạt động

1. Khởi tạo Chrome/Brave bằng `undetected-chromedriver`.
2. Nạp cookie và local storage từ `TEAMS_SESSION` hoặc `teams_session.txt`.
3. Mở cuộc trò chuyện được cấu hình.
4. Thu thập tin nhắn bằng network hook và DOM fallback.
5. Chuẩn hóa nội dung HTML, loại trùng và lọc tin theo ngày hôm qua.
6. Nối dữ liệu mới với dữ liệu cũ trong tab đích rồi ghi lại vào cột `A:D`.
7. Khi không ở chế độ `--dry-run`, khóa hàng tiêu đề, định dạng phần dữ liệu và điều chỉnh độ rộng cột.

## Yêu cầu

- Python 3.11 trở lên.
- Google Chrome hoặc Brave.
- ChromeDriver tương thích hoặc quyền để bot tự tải ChromeDriver.
- Tài khoản Microsoft Teams có quyền truy cập cuộc trò chuyện nguồn.
- Google Cloud project đã bật Google Sheets API.
- Google service account có quyền **Editor** trên bảng tính đích.
- Teams session còn hiệu lực.

## Cài đặt cục bộ

### 1. Tải mã nguồn

```bash
git clone https://github.com/TAHKInteractingAI/bot_sam_tong_the_crawler.git
cd bot_sam_tong_the_crawler
```

### 2. Tạo môi trường Python

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 3. Cài dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Tạo file cấu hình

Tạo `.env` từ `.env.example`:

```bash
# Windows
copy .env.example .env

# macOS/Linux
cp .env.example .env
```

Điền các giá trị trong `.env`:

```dotenv
TEAMS_CHAT=Ten_cuoc_tro_chuyen_Teams
SPREADSHEET_ID=ID_bang_tinh_Google_Sheets
REPORT_SHEET_NAME=crawl tổng thể
GOOGLE_CREDENTIALS=GOOGLE_CREDENTIALS.json
TEAMS_SESSION=Chuoi_session_zlib_base64
HEADLESS=true
```

Đặt file JSON Google service account tại `GOOGLE_CREDENTIALS.json` hoặc chỉ định đường dẫn khác cho `GOOGLE_CREDENTIALS`.

Chia sẻ bảng tính Google Sheets với địa chỉ `client_email` trong service account và cấp quyền **Editor**.

## Teams session

`TEAMS_SESSION` là chuỗi Base64 của dữ liệu đã nén bằng `zlib`. Dữ liệu sau khi giải nén cần có dạng:

```json
{
  "cookies": [],
  "localStorage": {}
}
```

Bot có thể đọc session từ biến môi trường `TEAMS_SESSION`. Nếu không tìm thấy biến này, bot sẽ thử đọc file `teams_session.txt` tại thư mục gốc.

Session chứa thông tin xác thực. Chỉ tạo và lưu session của tài khoản đã được phép truy cập cuộc trò chuyện. Không commit session, cookie, `.env`, service account hoặc screenshot có dữ liệu nhạy cảm.

## Chạy bot

Chạy thử để đăng nhập, thu thập và lọc dữ liệu nhưng không ghi Google Sheet:

```bash
python main.py --dry-run
```

Chạy cập nhật thật:

```bash
python main.py
```

Khi chạy thật, bot:

- Không ghi nếu ngày hôm qua không có tin hợp lệ.
- Tạo tab đích nếu tab chưa tồn tại.
- Ghi tiêu đề `Ngày`, `Giờ gửi`, `Người gửi`, `Nội dung`.
- Ghi dữ liệu vào cột `A:D`.
- Thay thế các dòng thuộc ngày hôm qua đã có trên Sheet.
- Giữ nguyên dữ liệu của các ngày khác.

## Cấu hình

| Biến | Bắt buộc | Mặc định | Mô tả |
| --- | --- | --- | --- |
| `TEAMS_CHAT` | Có | Không có | Tên cuộc trò chuyện hoặc nhóm Teams cần đọc. |
| `SPREADSHEET_ID` | Có | Không có | ID bảng tính Google Sheets trong URL. |
| `TEAMS_SESSION` | Có, trừ khi dùng `teams_session.txt` | Không có | Session Teams dạng zlib + Base64. |
| `GOOGLE_CREDENTIALS` | Có, trừ khi dùng file mặc định hoặc Application Default Credentials | Không có | Đường dẫn file JSON hoặc nội dung JSON service account. |
| `REPORT_SHEET_NAME` | Không | `crawl tổng thể` | Tên tab Google Sheets đích. |
| `HEADLESS` | Không | `true` | `false`, `0` hoặc `no` để chạy trình duyệt bằng cửa sổ giao diện. |
| `BROWSER_EXECUTABLE_PATH` | Không | Tự phát hiện | Đường dẫn Chrome/Brave cụ thể. |
| `CHROME_PATH` | Không | Tự phát hiện | Đường dẫn thay thế cho Chrome. |
| `BRAVE_PATH` | Không | Tự phát hiện | Đường dẫn thay thế cho Brave. |
| `PROXY_URL` | Không | Không có | Proxy server truyền cho Chrome. |
| `GCP_SA_KEY` | Không | Không có | Biến thay thế chứa JSON hoặc đường dẫn Google credentials. |
| `GCP_CREDENTIALS_JSON` | Không | Không có | Biến thay thế chứa JSON hoặc đường dẫn Google credentials. |

Đường dẫn credentials mặc định được bot tìm lần lượt gồm `GOOGLE_CREDENTIALS.json`, `service_account.json`, `gcp-credentials.json` và `credentials.json`. Nếu không tìm thấy file, bot thử Google Application Default Credentials.

## GitHub Actions

Workflow tại `.github/workflows/main.yml` hỗ trợ chạy thủ công, không có lịch cron.

Tạo các secret trong repository:

**Settings → Secrets and variables → Actions → Secrets**

| Secret | Giá trị |
| --- | --- |
| `GOOGLE_CREDENTIALS` | Toàn bộ nội dung JSON của Google service account. |
| `TEAMS_SESSION` | Chuỗi Teams session đã nén zlib và mã hóa Base64. |
| `SPREADSHEET_ID` | ID bảng tính Google Sheets đích. |
| `TEAMS_CHAT` | Tên cuộc trò chuyện hoặc nhóm Teams nguồn. |

Chạy thủ công tại:

**Actions → SAM Bot - Crawl Tong The Messages → Run workflow**

Trước khi chạy, chọn `dry_run`:

- `true`: chạy kiểm tra, không ghi Google Sheet.
- `false`: chạy cập nhật thật.

Tên tab đích có thể đặt bằng Repository variable `REPORT_SHEET_NAME`. Nếu không khai báo, workflow dùng `crawl tổng thể`.

Workflow Ubuntu cài Python 3.12, dependencies, chạy unit test rồi chạy bot ở chế độ headless. Workflow lưu screenshot khi có screenshot được tạo trong thư mục gốc.

## Kiểm thử

Chạy unit test parser:

```bash
python -m unittest -v test_parser
```

Test hiện tại tập trung vào làm sạch HTML, nhận diện tin hợp lệ, loại bỏ tin không liên quan và lọc tin theo ngày/múi giờ Việt Nam. Test không đăng nhập Teams hoặc ghi dữ liệu Google Sheets.

## Bảo mật

- Không commit `.env`, `teams_session.txt`, Google credentials hoặc screenshot chứa dữ liệu nhạy cảm.
- `.gitignore` đã loại trừ `.env`, `teams_session.txt`, các file credentials thường dùng và ảnh PNG.
- Kiểm tra `git status` trước khi commit.
- Nếu bí mật đã bị commit, thu hồi hoặc rotate credential và tạo lại Teams session thay vì chỉ xóa file khỏi commit mới.
- Bot ghi lại cột `A:D` của tab đích. Đổi cấu trúc cột hoặc xoá dữ liệu ngoài phạm vi bot có thể làm mất dữ liệu.
- Giao diện và endpoint nội bộ của Teams có thể thay đổi; cập nhật session và kiểm tra log khi workflow thất bại.

## Cấu trúc dự án

```text
.
├── .github/workflows/main.yml  # Workflow chạy thủ công
├── main.py                     # Entrypoint và tùy chọn --dry-run
├── requirements.txt            # Python dependencies
├── src/
│   ├── browser.py              # Phát hiện Chrome/Brave, ChromeDriver và network hook
│   ├── composer/
│   │   ├── report_parser.py    # Làm sạch HTML và lọc tin theo ngày
│   │   └── utils.py
│   ├── config.py               # Múi giờ và biến môi trường
│   ├── reporter.py             # Điều phối đăng nhập, crawl và cập nhật
│   ├── sheets.py               # Google Sheets API và merge dữ liệu
│   └── teams.py                # Session, đăng nhập, mở chat và thu thập tin
└── test_parser.py              # Unit test parser
```
