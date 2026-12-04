# 19 — Đưa UA Localizer lên PC văn phòng, mở ở `adc.manusora.com/chuyen-ngu`

Máy chủ: PC `DESKTOP-464IDDT` (Windows 10 Pro, 2× Xeon E5-2680 v4, RAM 64 GB). Thiết kế: [18_ua_localizer_rebuild.md](18_ua_localizer_rebuild.md).

**Gộp vào ADC web (chốt 2026-12-04):** tool nằm ở đường dẫn `/chuyen-ngu` của chính `adc.manusora.com`, nên đi chung cửa đăng nhập, chung phiên đăng nhập và chung policy với ADC. Phần xử lý vẫn chạy trên PC văn phòng: Worker của ADC chuyển riêng các request `/chuyen-ngu/*` về PC đó qua Cloudflare Tunnel.

```
UA mở https://adc.manusora.com/chuyen-ngu/
  → Cloudflare Access của ADC (đã đăng nhập ADC thì không phải đăng nhập lại)
  → Worker của ADC:
        /chuyen-ngu/*   → https://ualoc-origin.manusora.com → Tunnel → PC văn phòng 127.0.0.1:8090
        mọi đường khác  → Cloud Run (ADC web), như hiện nay
  → UA Localizer kiểm tra chữ ký đăng nhập (JWT của app ADC) + bảng người dùng của tool
```

PC không mở port nào ra Internet và không cần IP tĩnh.

- `ualoc-origin.manusora.com` là cửa sau của tunnel và không nằm sau Cloudflare Access, giống URL `run.app` của ADC.
- Ai gọi thẳng vào cửa này mà không có JWT hợp lệ của app ADC đều bị tool từ chối.

Thời gian: khoảng 1 giờ. Cần quyền Administrator trên PC, quyền sửa Zero Trust và Workers trong Cloudflare.

## 1. Chuẩn bị PC

1. **Không cho máy ngủ:** Settings → System → Power & sleep → Sleep: **Never**.
   - Nên bật thêm trong BIOS mục *Restore on AC power loss = Power On*, để máy tự bật lại sau khi mất điện.
2. **Cài Git for Windows** và **Python 3.11** (bản 64-bit từ python.org).
3. **ffmpeg:**
   - Tải `ffmpeg-release-essentials.zip` ở https://www.gyan.dev/ffmpeg/builds/ rồi giải nén vào `C:\ffmpeg`.
   - Hoặc chép `packaging\bin\ffmpeg.exe` và `ffprobe.exe` từ máy dev vào `C:\ffmpeg\bin`.
4. **Lấy code** (mở PowerShell):

   ```powershell
   git clone https://github.com/tuanvvk03-pixel/video-localization-tool.git C:\ualoc
   cd C:\ualoc
   git checkout rebuild/ua-localizer
   ```

   Nhánh `rebuild/ua-localizer` phải được đẩy lên GitHub trước. Repo riêng tư thì Git sẽ hỏi đăng nhập GitHub.
5. **Cài thư viện** (không cần torch/Demucs vì tiếng gốc được tắt hẳn):

   ```powershell
   py -3.11 -m venv .venv-ualoc
   .\.venv-ualoc\Scripts\python -m pip install -r ualoc\requirements.txt
   ```

## 2. File cấu hình `ualoc\.env`

1. Chép `ualoc\.env.example` thành `ualoc\.env`.
2. Ba key `OPENAI_API_KEY`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` lấy từ `ualoc\.env` trên máy dev. Chép bằng USB hoặc gõ tay, **không gửi qua chat hay email**.
3. Điền thêm:

   ```ini
   CF_TEAM_DOMAIN=manusora-adc.cloudflareaccess.com
   CF_ACCESS_AUD=
   UALOC_PUBLIC_HOST=adc.manusora.com
   UALOC_BASE_PATH=/chuyen-ngu
   UALOC_PARENT_URL=/
   UALOC_PARENT_NAME=ADC Report
   UALOC_ADC_API=https://<URL run.app của ADC>
   UALOC_ADMINS=email-cua-anh@gmail.com
   UALOC_DATA_DIR=D:\ualoc_data
   UALOC_ASR_DEVICE=cpu
   FFMPEG_BIN=C:\ffmpeg\bin\ffmpeg.exe
   FFPROBE_BIN=C:\ffmpeg\bin\ffprobe.exe
   ```

   - `CF_ACCESS_AUD`: **AUD của app Access `adc.manusora.com`**, đúng giá trị `CF_ACCESS_AUD` mà Cloud Run của ADC đang dùng. Lấy ở Zero Trust → Access → Applications → app ADC → Overview → *Application Audience (AUD) Tag*.
   - `UALOC_PARENT_URL`: thêm lối "← ADC Report" ở thanh bên của tool.
   - `UALOC_ADC_API`: URL Cloud Run của ADC, tức giá trị `ORIGIN` trong file `web/cloudflare_worker.js` của repo ADC, thêm `https://` ở đầu. Có dòng này thì tool dùng chung danh sách người dùng với ADC (mục 4.4). Repo này công khai nên URL đó không được ghi vào đây.
   - `UALOC_DATA_DIR`: đặt trên ổ còn trống nhiều nhất. Mỗi video ra nặng gần bằng video gốc, và một job 5 ngôn ngữ chiếm khoảng 200 MB.
   - `UALOC_ASR_DEVICE=cpu`: CPU 28 nhân chép lời đủ nhanh. Card GTX 1070 Ti cần thêm bộ CUDA 12 mới dùng được, không đáng công cài.
   - **Không** đặt `DEV_EMAIL` trong file này: biến đó bỏ qua bước đăng nhập.

## 3. Chạy thử trên chính PC (trước khi nối Cloudflare)

```powershell
cd C:\ualoc
$env:DEV_EMAIL = "email-cua-anh@gmail.com"
.\.venv-ualoc\Scripts\python -m ualoc.server
```

1. Mở http://127.0.0.1:8090/chuyen-ngu/ trên PC, tải một video lên, chọn 1–2 ngôn ngữ, chờ xong rồi tải về nghe thử.
2. Trên trang job, bấm **Nhật ký xử lý** để xem dòng `ASR: ...`. Con số trong ngoặc là thời gian chép lời trên máy này. Ghi lại con số đó cho docs/18.
3. Bấm `Ctrl+C` để dừng, rồi **đóng cửa sổ PowerShell** (để bỏ biến `DEV_EMAIL`).

## 4. Cloudflare

Làm trong https://dash.cloudflare.com (Workers) và https://one.dash.cloudflare.com (Zero Trust, team `manusora-adc`). Tên menu có thể hơi khác tuỳ thời điểm Cloudflare đổi giao diện.

### 4.1 Tạo tunnel

1. Zero Trust → **Networks → Tunnels → Create a tunnel → Cloudflared**, đặt tên `office-pc`.
2. Chọn **Windows**. Cloudflare hiện lệnh dạng `cloudflared.exe service install <TOKEN>`.
   - Cài `cloudflared` cho Windows theo link Cloudflare đưa.
   - Mở PowerShell **Run as Administrator** và chạy đúng lệnh đó.
   - `cloudflared` thành Windows service, tự chạy khi bật máy.
   - Token là bí mật: ai có nó thì dựng được tunnel thay máy anh.
3. Đợi trạng thái tunnel chuyển **Healthy**.

### 4.2 Cửa sau của tunnel

Trong tunnel `office-pc` → **Public Hostname** (có bản gọi là *Published application routes*) → **Add**:

| Trường | Giá trị |
|---|---|
| Subdomain | `ualoc-origin` |
| Domain | `manusora.com` |
| Type | `HTTP` |
| URL | `127.0.0.1:8090` |

- Cloudflare tự tạo bản ghi DNS.
- **Không** tạo Access Application cho `ualoc-origin.manusora.com`. Request đi qua Worker đã mang sẵn JWT của app ADC; thêm một lớp Access ở đây sẽ thay JWT đó bằng JWT khác không chứa email UA.

### 4.3 Cho Worker của ADC chuyển `/chuyen-ngu` về PC

Không cần tạo Access Application mới: app `adc.manusora.com` đã phủ mọi đường dẫn, kể cả `/chuyen-ngu`.

Bản sửa đã nằm sẵn trong repo ADC: `D:\phan tich\adc-cloud-pipeline\web\cloudflare_worker.js` (sửa ngày 2026-12-04, **chưa commit** bên repo ADC). Đưa lên Cloudflare như sau:

1. Mở file đó trên máy dev và chép **toàn bộ** nội dung.
2. Vào dashboard Cloudflare: **Workers & Pages → worker của ADC → Edit code**.
3. Xoá hết code cũ, dán code vừa chép, bấm **Deploy**.

Bước này làm trước hay sau khi có tunnel đều được, vì chỉ đường `/chuyen-ngu` đổi đích, mọi trang khác của ADC chạy như cũ.

Worker mới làm hai việc:

- Chuyển `/chuyen-ngu/*` về `ualoc-origin.manusora.com`; mọi đường khác vẫn về Cloud Run.
- Khi PC văn phòng tắt, mất mạng, hoặc tool chưa chạy: hiện trang tiếng Việt "Chuyển ngữ video đang tạm ngừng" thay cho trang lỗi 1033/502 của Cloudflare.
  - Các lệnh gọi `/chuyen-ngu/api/` nhận JSON `{"error": ...}`, nên ô báo lỗi trong tool hiện đúng câu đó.

Ghi chú kỹ thuật:

- Đường dẫn được chuyển nguyên, không bỏ tiền tố `/chuyen-ngu`; tool đã được cấu hình chạy dưới tiền tố đó (`UALOC_BASE_PATH`).
- Header `Cf-Access-Jwt-Assertion` và cookie `CF_Authorization` đi theo nguyên vẹn, như ADC đang làm với Cloud Run.
- ADC web không được dùng đường dẫn nào bắt đầu bằng `/chuyen-ngu`.
- **Giới hạn của Cloudflare gói miễn phí:** mỗi lần tải lên tối đa 100 MB (tool đặt 95 MB) và Worker 100.000 request mỗi ngày, chung cho cả ADC.
  - Trang job chỉ hỏi trạng thái 4 giây một lần trong lúc job đang chạy, nên tool dùng chỉ vài nghìn request mỗi ngày.

### 4.4 Dùng chung người dùng và menu với ADC

Chốt 2026-12-04: tool không giữ danh sách người dùng riêng nữa.

- Ai đang dùng ADC (có trong ADC → **Người dùng**, trạng thái đang dùng) thì mở được tool.
- Quản trị viên ADC cũng là quản trị viên tool. Email trong `UALOC_ADMINS` luôn là quản trị viên, để không ai tự khoá mình ra ngoài.
- Tắt hoặc xoá một người ở ADC thì người đó mất quyền ở cả hai, chậm nhất khoảng 2 phút.
- Trang **Người dùng** của tool chỉ còn: thống kê chi phí, nhật ký, và nút **Chặn** để chặn riêng tool mà vẫn để họ dùng ADC.

Cách chạy: mỗi lần có người mở tool, tool gọi `GET <UALOC_ADC_API>/api/toi` kèm JWT Cloudflare Access của chính người đó.

- ADC trả lời người đó là ai và vai trò gì, tra theo bảng `core.dim_user`.
- Tool dùng lại câu trả lời trong 60 giây.
- Khi ADC không trả lời được (chưa deploy `/api/toi`, Cloud Run lỗi), tool tạm dùng danh sách người dùng của chính nó.

Phần bên repo ADC (`D:\phan tichdc-cloud-pipeline`, sửa ngày 2026-12-04, **chưa commit**):

- `web/main.py`: route `/api/toi`.
- `web/templates/base.html`: nhóm menu "Công cụ" → **Chuyển ngữ video**, hiện cho mọi vai trò.
- `tests/test_api_toi.py`.

Deploy ADC: lệnh nằm ở CHANGELOG của repo ADC, mục 2026-12-04. Repo này công khai nên không ghi tên project GCP ở đây.

- Lần build đó lấy **toàn bộ thư mục `web/` đang có trên máy**, kể cả các thay đổi chưa commit khác.
- Dùng `gcloud run services update --image` như lần deploy 02/12, để giữ nguyên biến môi trường và số instance.

Deploy ADC trước hay sau khi thêm `UALOC_ADC_API` vào `.env` đều được.

## 5. Cho server tự chạy cùng Windows

Mở PowerShell **Run as Administrator**:

```powershell
cd C:\ualoc
powershell -ExecutionPolicy Bypass -File ualoc\deploy\install_task.ps1
```

Script tạo task **UA Localizer** trong Task Scheduler:

- chạy khi bật máy, kể cả khi chưa ai đăng nhập Windows;
- dừng thì 1 phút sau tự chạy lại;
- chạy dưới tài khoản Windows hiện tại, không chạy bằng SYSTEM.

Chạy xong, script in ra `UA Localizer is running`.

## 6. Kiểm tra từ máy khác

1. Từ điện thoại (tắt Wi-Fi văn phòng) hoặc máy khác, mở https://adc.manusora.com/chuyen-ngu/.
   - Đúng: nếu đã đăng nhập ADC thì vào thẳng tool với tên anh và vai trò **Quản trị**; thanh bên có "← ADC Report".
2. Mở https://ualoc-origin.manusora.com/chuyen-ngu/ trực tiếp: phải ra trang **"Chưa vào được"**, vì request không có JWT.
3. Không cần thêm UA vào tool: ai dùng được ADC thì mở được tool (mục 4.4).
   - Chưa đặt `UALOC_ADC_API` hoặc ADC chưa deploy `/api/toi`: tool tạm dùng danh sách riêng, nên vào **Người dùng** thêm từng UA (email + tên).

## 7. Khi một UA nghỉ việc

1. Trong ADC: **Người dùng** → tắt hoặc xoá người đó. Họ mất quyền ở cả ADC lẫn tool, chậm nhất khoảng 2 phút, kể cả với link tải đã lấy từ trước.
2. Trong Cloudflare: gỡ email khỏi policy của ADC, để họ không qua được cả cửa đăng nhập.
3. Chỉ muốn cấm dùng tool mà vẫn cho dùng ADC: trong tool, **Người dùng** → **Chặn**.

Các video người đó đã làm vẫn còn, quản trị viên xem được.

## 8. Vận hành

| Việc | Cách làm |
|---|---|
| Xem log | `C:\ualoc\ualoc_logs\server-YYYYMMDD.log`, giữ 30 ngày. Nhật ký từng job: trang job → **Nhật ký xử lý** |
| Cập nhật code | PowerShell (Admin): `powershell -ExecutionPolicy Bypass -File ualoc\deploy\update.ps1`. Job đang chạy sẽ tự chạy lại sau khi khởi động lại |
| Dừng / chạy tay | Task Scheduler → **UA Localizer** → End / Run |
| Sao lưu | Mỗi tuần chép `D:\ualoc_data\ualoc.sqlite3` và `voice_speeds.json`. Video không cần sao lưu: tự xoá sau 30 ngày |
| Ổ đĩa | Trang **Người dùng** hiện dung lượng còn trống. Dưới 30 GB thì tool tự xoá job cũ nhất; dưới 3 GB thì từ chối chạy job mới |
| Hạn mức Azure | Trang **Người dùng** hiện số ký tự đã dùng trong tháng. Gói F0 cho 500.000 ký tự mỗi tháng, tức khoảng 550 video-ngôn ngữ cỡ video demo (26 giây, khoảng 900 ký tự mỗi bản lần chạy đầu). **Hết hạn mức thì Azure từ chối cho tới đầu tháng sau** |
| Lên gói trả phí | Azure Portal → Speech resource → **Pricing tier** → S0. Sau đó thêm `UALOC_AZURE_MAX_PER_MIN=600` vào `.env` và chạy `update.ps1` (hoặc khởi động lại task) |
| Đổi key bị lộ | Azure: Speech resource → **Keys and Endpoint** → Regenerate. OpenAI: tạo key mới, xoá key cũ. Sửa `.env`, rồi khởi động lại task |

**Dấu hiệu cần lên S0:**

- Số ký tự trong tháng sắp chạm 500.000.
- Hoặc UA phải chờ lâu khi nhiều người cùng chạy: gói F0 chỉ cho 20 lệnh mỗi phút, nên một video 5 ngôn ngữ đã mất khoảng 3 phút, và các job phải xếp hàng chờ nhau.

## Phương án dự phòng: tên miền riêng

Nếu không muốn sửa Worker của ADC, tool vẫn chạy được ở một tên miền riêng, ví dụ `loc.manusora.com`:

- Trong `.env`: bỏ `UALOC_BASE_PATH` và `UALOC_PARENT_*`, đặt `UALOC_PUBLIC_HOST=loc.manusora.com`.
- Tunnel: public hostname `loc` trỏ về `127.0.0.1:8090`.
- Access: tạo một Access Application riêng cho `loc.manusora.com`, chọn cùng policy với ADC.
- `CF_ACCESS_AUD`: lấy AUD của app mới này.
