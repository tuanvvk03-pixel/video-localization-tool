# ualoc: UA Localizer

Lồng tiếng lại một video quảng cáo gốc ra nhiều ngôn ngữ, để chạy quảng cáo Meta.
Thiết kế và lộ trình: [docs/18_ua_localizer_rebuild.md](../docs/18_ua_localizer_rebuild.md).

- `ualoc/core`: thư viện pipeline, không có HTTP.
- `ualoc/server`: web app cho team UA (đăng nhập qua Cloudflare Access, hàng đợi job). Đưa lên PC văn phòng: [docs/19_ua_localizer_deploy.md](../docs/19_ua_localizer_deploy.md).
- `python -m ualoc`: dòng lệnh, dùng để thử nghiệm.

## Cài đặt (Windows, PowerShell, từ thư mục gốc repo)

```powershell
py -3.11 -m venv .venv-ualoc
.\.venv-ualoc\Scripts\python -m pip install -r ualoc\requirements.txt
```

- Cần thêm `ffmpeg` và `ffprobe`: để trong `PATH`, hoặc khai báo qua `FFMPEG_BIN` / `FFPROBE_BIN`.
- Muốn giữ nhạc nền (`--original-audio keep-bed`) hoặc thử giọng Edge thì cài thêm các gói tuỳ chọn ghi cuối `requirements.txt`. Mặc định tiếng gốc bị tắt hẳn nên không cần.

## Chạy web trên máy mình

```powershell
$env:DEV_EMAIL = "ban@gmail.com"     # bỏ qua đăng nhập; chỉ dùng trên máy dev
$env:UALOC_ADMINS = "ban@gmail.com"
.\.venv-ualoc\Scripts\python -m ualoc.server
```

Mở http://127.0.0.1:8090 (tự chuyển sang `/chuyen-ngu/` nếu `.env` có `UALOC_BASE_PATH`). Dữ liệu (job, video, database) nằm ở `ualoc_data\` (đổi bằng `UALOC_DATA_DIR`). Các biến của server có trong `ualoc/.env.example`.

Chạy test: `.\.venv-ualoc\Scripts\python -m pytest ualoc\tests -q`.

## Cấu hình: `ualoc/.env`

Chép `ualoc/.env.example` thành `ualoc/.env` rồi điền các giá trị. Git bỏ qua file `.env`.

**Giá trị trong file được ưu tiên hơn biến môi trường.** Lý do: một key cũ còn nằm trong biến môi trường Windows sẽ âm thầm che mất key mới. Máy dev đã gặp đúng chuyện này.

| Biến | Bắt buộc | Ghi chú |
|---|---|---|
| `OPENAI_API_KEY` | có | GPT viết lại kịch bản theo từng ngôn ngữ |
| `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` | có, với `--tts azure` | xem mục [Lấy key Azure Speech miễn phí](#lấy-key-azure-speech-miễn-phí) |
| `UALOC_AZURE_MAX_PER_MIN` | không | mặc định 18 (gói F0 cho tối đa 20 lệnh/60 s); tăng lên khi dùng S0 |
| `UALOC_LLM_MODEL` | không | mặc định `gpt-5.4` |
| `UALOC_ASR_DEVICE` | không | `auto` (mặc định), `cpu`, `cuda` |

## Dùng

```powershell
# Liệt kê giọng (lọc theo ngôn ngữ, giới tính)
.\.venv-ualoc\Scripts\python -m ualoc voices --locale es --gender Female

# Localize: mỗi --voice là một ngôn ngữ
.\.venv-ualoc\Scripts\python -m ualoc localize "UA Video Demo\V55_English_9.mp4" `
    --voice es-MX-DaliaNeural --voice pt-BR-FranciscaNeural --voice ja-JP-NanamiNeural `
    --glossary "TênApp"
```

- **Đầu ra:** `<thư mục video>\localized\V55_Spanish_9.mp4`, …
- **Báo cáo:** `localized\.work\<tên video>\report.json` cho lần chạy mới nhất; mọi lần chạy được giữ trong `reports\`. Mỗi giọng có thêm `lines.json`: từng câu, độ lấp khung, tốc độ đọc.
- **Chạy lại:** dùng lại cache, không tốn thêm lệnh gọi API.
- **Kịch bản có sẵn** (đã sửa tay, hoặc do người bản xứ dịch): truyền vào bằng `--script file.json`, theo dạng `{"es-MX": {"1": "câu 1", ...}}`.
- **`--tts edge`** chỉ để thử nghiệm khi chưa có key Azure. Không dùng video tạo bằng Edge để chạy quảng cáo.

## Lấy key Azure Speech miễn phí

**Gói miễn phí (F0) cho:**

- 0,5 triệu ký tự giọng Neural mỗi tháng. Với video 26 giây, con số này đủ cho khoảng 800–1.500 phiên bản ngôn ngữ mỗi tháng.
- Tối đa 20 lệnh mỗi 60 giây, không nới được. Tool tự chờ, nên chạy chậm hơn chứ không lỗi.

Khi cả team dùng thật, nên chuyển lên S0 (trả theo ký tự).

Nguồn: [bảng giá](https://azure.microsoft.com/en-us/pricing/details/speech/), [giới hạn](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-services-quotas-and-limits).

### Bước 1. Tạo tài khoản Azure

1. Vào https://azure.microsoft.com/free.
2. Đăng nhập bằng tài khoản Microsoft (tạo mới bằng email cá nhân cũng được).
3. Chuẩn bị số điện thoại và thẻ Visa/Mastercard (không dùng thẻ trả trước) để xác minh danh tính.
   - Azure có thể tạm giữ 1 USD rồi hoàn lại.
   - Thẻ không bị trừ tiền nếu anh không tự nâng cấp lên gói trả phí.

### Bước 2. Tạo Speech resource

1. Vào https://portal.azure.com, gõ `Speech` vào ô tìm kiếm trên cùng, chọn **Speech service**, rồi bấm **Create**. Cũng có thể mở thẳng link: https://portal.azure.com/#create/Microsoft.CognitiveServicesSpeechServices
2. Điền các trường:

   | Trường | Giá trị |
   |---|---|
   | Subscription | gói vừa tạo (thường tên "Azure subscription 1") |
   | Resource group | **Create new** → `ua-localizer` |
   | Region | **Southeast Asia** (Singapore, gần Việt Nam nhất) |
   | Name | ví dụ `ua-localizer-speech`; nếu báo trùng tên thì thêm số |
   | Pricing tier | **Free F0** |

3. Bấm **Review + create** → **Create**. Chờ khoảng một phút, rồi bấm **Go to resource**.

Microsoft đang dần chuyển các dịch vụ AI sang "Foundry". Nếu form không có lựa chọn **Free F0**, hãy chụp màn hình form gửi lại để xử lý tiếp.

### Bước 3. Lấy key và region

Trong resource vừa tạo, mở menu trái **Resource Management → Keys and Endpoint**:

- **KEY 1** là giá trị của `AZURE_SPEECH_KEY`.
- **Location/Region** (ví dụ `southeastasia`) là giá trị của `AZURE_SPEECH_REGION`.

### Bước 4. Đưa key vào tool

Mở `ualoc/.env` và điền:

```
AZURE_SPEECH_KEY=<KEY 1>
AZURE_SPEECH_REGION=southeastasia
```

- Không gửi key qua chat hay email.
- Nếu nghi key bị lộ: vào **Keys and Endpoint → Regenerate Key 1**, rồi điền key mới vào `.env`.

### Bước 5. Kiểm tra

```powershell
.\.venv-ualoc\Scripts\python -m ualoc voices --locale vi-VN
```

Lệnh liệt kê được các giọng tiếng Việt từ Azure là key đã dùng được.

## Test

```powershell
.\.venv-ualoc\Scripts\python -m pytest ualoc\tests -q
```
