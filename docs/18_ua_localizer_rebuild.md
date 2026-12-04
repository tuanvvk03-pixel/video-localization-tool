# 18 — Xây lại thành "UA Localizer": 1 video gốc → N ngôn ngữ cho quảng cáo Meta

> **Trạng thái:** ĐÃ CHỐT HƯỚNG (2026-12-04). Phase 0 đã chạy với GPT thật, đạt các tiêu chí về thời lượng; chỉ còn chờ key Azure Speech (§9).
> **Code:** `ualoc/` trên nhánh `rebuild/ua-localizer`. Hướng dẫn chạy ở [ualoc/README.md](../ualoc/README.md).
> **Code cũ** (`engine/`, `desktop/`, `frontend/`) giữ nguyên, chạy được như trước cho tới khi bản mới thay thế được.

## 1. Mục tiêu

- **Người dùng:** team UA Marketing chạy quảng cáo Meta cho app Android kiếm tiền bằng quảng cáo trong app (IAA), nhắm thị trường toàn cầu.
- **Luồng:** tải lên 1 video gốc → chọn 1 hoặc nhiều ngôn ngữ, mỗi ngôn ngữ một giọng → tool tự localize → tải về bộ video sẵn sàng đưa lên Ads Manager.
- **Bảo mật:** mỗi UA có tài khoản riêng. UA nghỉ việc thì khoá tài khoản người đó, người khác không bị ảnh hưởng.

**Thước đo thành công**

1. Với 1 video × 5 ngôn ngữ: UA thao tác dưới 2 phút, chờ dưới 10 phút.
2. Video đầu ra dài đúng bằng bản gốc (lệch không quá 1 khung hình); nhạc nền và hiệu ứng âm thanh, nếu có, giữ nguyên.
3. Giọng đọc tự nhiên: ít nhất 90% số câu có tốc độ ≤ 1,15×; trung bình mỗi câu lấp ≥ 85% khung thời gian, để người mẫu không mấp máy môi khi đã hết tiếng.
4. Khoá tài khoản một UA có hiệu lực ngay ở thao tác kế tiếp của người đó.

## 2. Đo trên video demo

Video `UA Video Demo/V55_English_9.mp4`:

| | |
|---|---|
| Khung hình | 1080×1920 (9:16), 25 fps, H.264 |
| Âm thanh | AAC 48 kHz stereo, −20,5 LUFS |
| Độ dài | 26,28 s |
| Nội dung | 1 người mẫu nói thẳng vào camera, không có chữ cứng trên hình |
| Lời thoại | 8 câu, 83 từ ≈ **3,2 từ/giây**; có câu tới 23 ký tự/giây; nghỉ giữa câu chỉ 0,4–0,5 s |
| Nhạc nền | **Không có.** Mức ồn nền khi đang nói là −68 dBFS (gần như im lặng) |

**Hệ quả cho thiết kế**

- **Khớp thời lượng là vấn đề số 1, và phải xét cả hai chiều.** Câu dài quá thì phải đọc nhanh hoặc rút gọn. Câu ngắn quá thì người mẫu vẫn mấp máy môi khi đã hết tiếng. Vì vậy GPT phải viết lại từng câu theo một ngân sách ký tự chính xác (transcreation), và ngân sách đó phải tính từ tốc độ đọc thật của giọng được chọn (§6.1).
- **Không phải video nào cũng có nhạc nền.** Tool tự đo mức ồn nền và chỉ chạy tách nhạc (Demucs, khoảng 85 giây CPU cho video 26 giây) khi thật sự có nhạc.
- **Không cần phụ đề** (đã chốt), nên khâu xuất chỉ thay âm thanh và giữ nguyên hình: chất lượng hình không đổi, và mỗi ngôn ngữ xuất xong trong khoảng 2,5 giây.

## 3. Hiện trạng repo, và vì sao xây lại

Quy mô code cũ: engine khoảng 23.300 dòng Python (cộng 11.300 dòng test), desktop server khoảng 6.500 dòng, giao diện Svelte khoảng 7.400 dòng. Code cũ được xây cho mô hình "1 job = 1 video × 1 ngôn ngữ, 1 người dùng, desktop". Giả định này có mặt ở mọi tầng, trong khi UA Localizer cần N ngôn ngữ chạy song song cho nhiều người dùng, có phân quyền.

**Cách làm:** viết mới `ualoc/` gọn và chỉ phục vụ đúng mục tiêu này; mượn lại cách làm và bài học từ code cũ (§7.1). Các phần sau không đưa sang: OCR, tải video từ URL, video dài, import SRT, phụ đề, ví token + SePay, desktop shell (pywebview/PyInstaller). Hai công cụ ghép video (composite, reel) giữ nguyên ở code cũ.

## 4. Các quyết định đã chốt (2026-12-04)

| Vấn đề | Quyết định |
|---|---|
| Nền tảng | **Web app nội bộ** |
| Giọng đọc | **Giọng chuẩn Azure Neural TTS.** UA tự chọn giọng phù hợp với từng video |
| Ngôn ngữ | **Không giới hạn**: mọi ngôn ngữ Azure hỗ trợ (thị trường Global) |
| Phụ đề | **Không cần** |
| Server | **PC văn phòng** `DESKTOP-464IDDT` (chốt 2026-12-04): Windows 10 Pro, 2× Xeon E5-2680 v4 (28 nhân/56 luồng), RAM 64 GB, GTX 1070 Ti 8 GB, hai SSD còn trống khoảng 180 GB |
| Địa chỉ | **Gộp vào ADC web** (chốt 2026-12-04): `adc.manusora.com/chuyen-ngu`. Chung tên miền, chung phiên đăng nhập và policy Cloudflare với ADC; Worker của ADC chuyển `/chuyen-ngu/*` về PC văn phòng. Phương án dự phòng là tên miền riêng (`loc.manusora.com`) |
| Backend | **Tách khỏi `novel_tool`/manusora.** Không dùng SePay, ví token |
| Đăng nhập | Công ty không dùng Google Workspace; UA dùng email cá nhân. **Làm giống ADC web** (`D:\phan tich\adc-cloud-pipeline`): Cloudflare Access + bảng người dùng (§4.1) |
| Âm thanh gốc | **Tắt toàn bộ** (chốt 2026-12-04): video ra chỉ có giọng đọc mới. Chưa tách nhạc nền; chế độ giữ nhạc nền bằng Demucs vẫn có trong core (`--original-audio keep-bed`) nhưng web chưa bật |
| Giao diện | **FastAPI + Jinja2 + JS thuần, cùng bảng màu và bố cục với ADC web**, thay cho Svelte như dự tính ban đầu: cùng một kiểu với tool UA đang quen, không cần bước build |

**Vì sao chọn web chứ không chọn desktop có khoá:** muốn thu hồi được quyền thì desktop vẫn phải có server, vừa để kiểm tra khoá, vừa để giữ API key OpenAI/Azure (key nhúng trong app thì UA nghỉ việc vẫn mang theo được). Đằng nào cũng có server thì cho xử lý chạy luôn trên server. Kết quả: không phải cài gì lên máy UA, cập nhật một lần là mọi người có bản mới, và khoá tài khoản có hiệu lực ngay.

### 4.1 Đăng nhập và phân quyền: làm giống ADC web

Đăng nhập theo đúng cách `web/auth.py` và `web/user_admin.py` của `adc-cloud-pipeline` đang làm, để UA dùng **cùng một email và cùng một cửa đăng nhập** cho mọi tool của công ty.

1. **Xác thực bằng Cloudflare Access**, dùng cùng team `manusora-adc` với ADC web.
   - UA đăng nhập bằng email cá nhân ở trang đăng nhập của Cloudflare.
   - Tool nằm ở `adc.manusora.com/chuyen-ngu`, dưới chính Access Application của ADC. Vì vậy JWT mang `aud` của app ADC, và tool kiểm tra đúng `aud` đó.
   - Tool không lưu mật khẩu nào và không có chức năng tự đăng ký.
2. **Ứng dụng tự kiểm tra ở mỗi request:**
   - Xác minh chữ ký JWT mà Cloudflare gắn vào request: header `Cf-Access-Jwt-Assertion` hoặc cookie `CF_Authorization`. Khoá công khai lấy từ `https://manusora-adc.cloudflareaccess.com/cdn-cgi/access/certs`; kiểm tra cả `aud` (của Access Application) lẫn `iss`.
   - Lấy email từ JWT, rồi tra bảng người dùng: chỉ email **có trong bảng và đang `active`** mới dùng được tool.
   - Lớp này chặn những ai gọi thẳng vào server mà không đi qua Cloudflare.
3. **Bảng người dùng của tool** (SQLite, bảng `users`): `email`, `name`, `role` (UA | ADMIN), `active`. Người dùng hai email thì thêm cả hai dòng, cùng tên. Quản trị viên đầu tiên khai qua biến `UALOC_ADMINS`.
   - Trang **Người dùng** dành cho ADMIN: thêm người, khoá, mở lại.
   - Khoá thì giữ lại dòng, để còn dấu vết và mở lại được.
   - Không được tự khoá mình, không được khoá ADMIN cuối cùng, giống `user_admin.doi_trang_thai`.
   - Có thể dùng thẳng `core.dim_user` trên BigQuery để chỉ phải quản lý một danh sách. Nhưng khi đó server cần khoá service account GCP, trong khi server có thể là PC văn phòng. Vì vậy đề xuất làm bảng riêng trước.
4. **Khi UA nghỉ việc:**
   - Gỡ email khỏi policy Cloudflare Access: người đó bị chặn từ ngoài cửa ở **mọi tool dùng chung policy, cùng một lúc** (ADC web và UA Localizer).
   - Khoá trong trang Người dùng của tool là lớp thứ hai, có hiệu lực ngay ở request kế tiếp.
5. **Form ghi** (upload, thêm người…) kiểm tra header Origin để chống CSRF.
6. **Nhật ký `audit`:** tạo job, dừng, chạy lại, xoá; thêm, sửa, khoá, mở người dùng; xoá file tự động. Chưa ghi lượt tải về.
7. **Không có link tải công khai:** mỗi lượt tải đều đi qua đăng nhập và kiểm tra chủ job, nên link chép cho người khác hay link cũ của người đã bị khoá đều không dùng được. UA chỉ thấy job của mình; quản trị viên thấy mọi job. Video nguồn và kết quả tự xoá sau 30 ngày (`UALOC_RETENTION_DAYS`), và sớm hơn nếu ổ đĩa còn dưới 30 GB (`UALOC_MIN_FREE_GB`).
8. **API key OpenAI/Azure chỉ nằm trên server** (`ualoc/.env` hoặc biến môi trường), không bao giờ gửi về trình duyệt.
9. **Server không mở port ra Internet:**
   - `cloudflared` (Cloudflare Tunnel) chạy trên server và kết nối ra ngoài; ứng dụng chỉ nghe ở `127.0.0.1`.
   - Cách này dùng được cho cả PC văn phòng lẫn VPS, và không có URL công khai nào để đi vòng qua Cloudflare. ADC web trên Cloud Run thì có URL `run.app` công khai, nên phải dựa vào bước kiểm tra JWT để chặn.
10. **Khi phát triển trên máy local:** dùng biến `DEV_EMAIL` như ADC web để bỏ qua bước kiểm tra JWT. Trên server phải để trống biến này.

## 5. Thiết kế sản phẩm

### 5.1 Luồng người dùng (1 màn hình chính)

**Bản web đã có (2026-12-04):**

1. Chọn preset của app (tuỳ chọn): điền sẵn bộ giọng, ghi chú văn phong, từ giữ nguyên.
2. Kéo thả một hoặc nhiều video (mỗi video thành một job, có thanh tiến trình tải lên).
3. Chọn giọng theo ngôn ngữ: tìm bằng tên tiếng Việt hoặc tiếng Anh, lọc Nam/Nữ, nghe thử, "dùng lại bộ giọng lần trước".
4. Trang tiến độ tự cập nhật (tab trình duyệt hiện số ngôn ngữ đã xong); xem thử từng video, tải từng file hoặc zip.
5. Sửa lời từng ngôn ngữ:
   - Bộ đếm ký tự báo câu vừa khung (xanh), hơi ngắn hoặc hơi dài (vàng), hay quá dài (đỏ).
   - Lời đã sửa được đọc đúng từng chữ; chỉ ngôn ngữ đó được làm lại.
6. Thêm ngôn ngữ hoặc đổi giọng cho job đã xong mà không phải tải video lại.

Phần thiết kế dưới đây vẫn chưa làm: gợi ý giọng cùng giới tính với người nói, mẫu tên file theo app.

Thiết kế đầy đủ:

1. Kéo thả một hoặc nhiều video.
2. Chọn **App** (tuỳ chọn). Mỗi app là một preset gồm: tên app và glossary, bộ ngôn ngữ cùng giọng hay dùng, mẫu tên file.
3. **Chọn ngôn ngữ và giọng:**
   - Tìm ngôn ngữ, rồi chọn giọng của ngôn ngữ đó.
   - Lọc giọng theo giới tính; nghe thử từng giọng.
   - Tool gợi ý trước các giọng cùng giới tính với người nói trong video.
   - Giọng đã chọn được lưu vào preset của app, lần sau không phải chọn lại.
4. Bấm **Localize**. Mỗi ngôn ngữ có một thẻ tiến độ riêng; ngôn ngữ nào xong trước thì xem và tải được trước.
5. *(Tuỳ chọn)* Xem kịch bản của một ngôn ngữ và sửa câu. Tool chỉ tạo lại giọng cho câu vừa sửa, rồi xuất lại video.
6. Tải từng file, hoặc tải tất cả trong một file `.zip`.

### 5.2 Đầu ra

- **Tên file:** `V55_English_9.mp4` → `V55_Spanish_9.mp4`, tức thay tên ngôn ngữ gốc trong tên file bằng ngôn ngữ đích. Nếu lô có hai biến thể của cùng một ngôn ngữ thì thêm mã vùng: `V55_Spanish-MX_9`, `V55_Spanish-ES_9`. Nếu tên file gốc không chứa tên ngôn ngữ thì thêm mã ngôn ngữ vào cuối: `promo_es-MX.mp4`.
- **Video:** hình giữ nguyên, không mã hoá lại. Âm thanh AAC 48 kHz, độ lớn khớp với bản gốc. Độ dài đúng bằng bản gốc.
- **Báo cáo QC theo từng ngôn ngữ:** câu nào phải đọc nhanh hơn, câu nào đã được rút gọn, mức lấp đầy khung thời gian của từng câu.

### 5.3 Ngoài phạm vi MVP (ghi nhận để làm sau)

- Lip-sync; dịch chữ cứng trên hình; xuất thêm khung hình 4:5 và 1:1.
- Dịch luôn primary text và headline của quảng cáo; đẩy video thẳng lên Meta.
- QC tự động bằng cách cho Whisper nghe lại bản lồng tiếng rồi so với kịch bản. Đã thử tay ở Phase 0 và cho kết quả khớp.

## 6. Pipeline (đã cài trong `ualoc/core`)

**Phần dùng chung (chạy 1 lần cho mỗi video gốc, có cache)**

1. Đọc thông tin video; tách âm thanh ra 2 bản: 48 kHz stereo để trộn, 16 kHz mono để chép lời.
2. **Chép lời** bằng faster-whisper, có mốc thời gian từng từ. Dùng GPU nếu dùng được; nếu GPU có mặt nhưng hỏng thì tự chuyển sang CPU. Model chỉ nạp một lần cho mỗi process.
3. **Gom các từ thành câu:** cắt ở dấu chấm câu, hoặc ở khoảng nghỉ ≥ 0,6 s; câu dài hơn 6 s thì tách tiếp ở dấu phẩy.
4. **Âm thanh gốc:** mặc định **tắt hẳn** (`MUTE`), bỏ qua bước 4 bên dưới. Chỉ khi chọn `keep-bed` mới dò nhạc nền.
   **Dò nhạc nền:** lấy 5% số khung 50 ms im nhất trong đoạn có lời thoại. Dưới −50 dBFS nghĩa là chỉ có giọng nói, bỏ qua Demucs. Ngược lại thì tách bằng Demucs `htdemucs` ra nền + giọng.
   - Không dùng mốc thời gian của Whisper để tìm khoảng nghỉ: Whisper hay đặt điểm kết thúc từ hơi sớm, nên "khoảng nghỉ" bị lẫn đuôi giọng nói và đo ra quá to. Phase 0 đã bị lỗi này: báo −39 dB, trong khi thật là −68 dB.

**Phần theo từng ngôn ngữ (chạy song song, tối đa 4 ngôn ngữ cùng lúc; trong mỗi ngôn ngữ, 3 câu cùng lúc)**

5. **Transcreate:** GPT viết lại kịch bản theo văn quảng cáo của người bản xứ. Tên app và các mục trong glossary giữ nguyên. UA thêm được **ghi chú văn phong** (viết tiếng Việt cũng được), ví dụ "tiếng Việt xưng 'mình', gọi người xem là 'bạn'": lần chạy đầu bằng Azure, GPT để người nói xưng "tôi", nghe cứng; có ghi chú thì ra "Để mình chỉ bạn nha". Mỗi câu có hai con số:
   - `target_chars` = độ dài khung × tốc độ đọc thật của giọng. Đây là độ dài lấp vừa khung ở tốc độ tự nhiên.
   - `max_chars` = 110% của `target_chars`, vì đọc nhanh hơn tới 15% vẫn nghe tự nhiên.
   - Lý do đặt như vậy: lúc đầu yêu cầu là "không vượt quá X", và GPT luôn viết ngắn hơn hẳn X. Ví dụ một câu tiếng Nhật chỉ dùng 19/29 ký tự, khiến câu đó chỉ lấp được 56% khung.
6. **TTS từng câu,** có cache theo (engine, giọng, tốc độ, nội dung câu); khoảng lặng đầu/cuối câu được cắt bỏ.
7. **Khớp thời lượng** (§6.1).
8. **Ghép track giọng:** mỗi câu đặt đúng tại thời điểm bắt đầu của câu gốc; chỉnh độ lớn cho bằng giọng gốc; trộn với nền nếu có.
9. **Xuất:** giữ nguyên hình (`-c:v copy`), thay âm thanh; có limiter chặn đỉnh nhưng không đổi độ lớn chung.
10. **Báo cáo:** `report.json` cho cả lô, `lines.json` cho từng ngôn ngữ.

### 6.1 Khớp thời lượng

Mỗi câu có một khung thời gian, bắt đầu từ lúc người mẫu bắt đầu nói câu đó. Khung được mượn thêm tối đa 70% khoảng nghỉ phía sau. Câu cuối được kéo dài tới gần hết video.

**Câu đọc ra dài hơn khung** — xử lý theo thứ tự, cách nào ít ảnh hưởng chất lượng nhất làm trước:

1. Đọc nhanh hơn tối đa 15% (dùng SSML rate của Azure, không tua âm thanh).
2. Nhờ GPT rút gọn **riêng câu đó**, nói rõ số ký tự tối đa; được thử tối đa 2 lần.
3. Đọc nhanh hơn tối đa 25%.
4. Nén âm thanh cho vừa khung, và đánh dấu câu đó để người dùng sửa tay.

**Câu đọc ra ngắn hơn khung:**

- Lấp dưới 85% khung: đọc chậm lại 6%, mức tai thường không nhận ra.
- Vẫn lấp dưới 80%: gửi tất cả các câu như vậy của ngôn ngữ đó cho GPT trong **một lệnh gọi**, yêu cầu viết đầy đủ, tự nhiên hơn nhưng không thêm thông tin mới. Bản mới chỉ được giữ nếu lấp khung tốt hơn mà vẫn không phải đọc nhanh quá 1,15×.

**Học tốc độ của từng giọng:** sau mỗi lần chạy, tool ghi tốc độ đọc thật của giọng vào `voice_speeds.json`, và lần sau tính ngân sách theo con số này. Số đo lệch khá xa so với ước lượng ban đầu (đơn vị: ký tự/giây; con số sau 2–3 lần chạy Phase 0):

| Giọng | Ước lượng ban đầu | Đo thật |
|---|---|---|
| es-MX-DaliaNeural | 15 | 18,1 |
| pt-BR-FranciscaNeural | 15 | 16,9 |
| de-DE-TanjaNeural | 14 | 15,3 |
| ja-JP-NanamiNeural | 7,5 | 6,1 |
| vi-VN-HoaiMyNeural | 12,5 | 16,7 |

**Kịch bản lưu sau khi khớp:** kịch bản được lưu ở trạng thái sau khi khớp, gồm cả những câu đã rút gọn. Nhờ vậy khi chạy lại, tool không gọi GPT lần nào và không phải TTS lại câu nào.

### 6.2 Giọng đọc

- **Production:** Azure Speech qua REST API, xuất 48 kHz PCM. Danh sách giọng lấy thẳng từ Azure (`/voices/list`), gồm giới tính, tên ngôn ngữ, các style và "tính cách" giọng (tươi sáng, ấm áp…, hiện khi rê chuột). Nhờ vậy UA chọn được mọi giọng Azure có, không phải duy trì danh sách thủ công.
  - Web chỉ hiện **giọng Neural chuẩn, trạng thái GA**: 552 giọng, 150 ngôn ngữ/vùng (2026-12-04). Ẩn giọng HD/Dragon (giá khác, không có trong gói F0) và giọng Preview (có thể đổi hoặc biến mất trong khi quảng cáo còn chạy).
  - Nghe thử: một câu mẫu kiểu quảng cáo, GPT dịch một lần cho mỗi ngôn ngữ; file nghe thử lưu lại, lần sau phát ngay.
- **Edge-TTS chỉ dùng để thử nghiệm** khi chưa có key Azure. Edge-TTS nói cùng các giọng Neural của Microsoft, nhưng không phải API chính thức, nên tool luôn in cảnh báo khi chạy với Edge. Không dùng video tạo bằng Edge để chạy quảng cáo.
  - Ở Phase 0, dịch vụ Edge đã chặn giọng tiếng Việt từ IP của máy dev sau vài lần chạy. Một dịch vụ không chính thức thì không thể làm nền cho tool của cả team.

**Gói Azure miễn phí (F0)** — nguồn: [quotas](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-services-quotas-and-limits), [bảng giá](https://azure.microsoft.com/en-us/pricing/details/speech/):

- **Ký tự:** 0,5 triệu ký tự giọng Neural mỗi tháng. Ở Phase 0, mỗi ngôn ngữ của video 26 giây dùng khoảng 9–16 lệnh, tổng khoảng 300–600 ký tự (gồm cả các câu tạo lại). Như vậy đủ cho khoảng 800–1.500 phiên bản ngôn ngữ mỗi tháng với video cỡ này.
- **Tốc độ gọi:** tối đa 20 lệnh mỗi 60 giây, và **không nới được**. Tool tự giới hạn ở 18 lệnh/phút cho mỗi key (biến `UALOC_AZURE_MAX_PER_MIN`), nên chạy chậm lại chứ không lỗi. Với 1 video × 5 ngôn ngữ (khoảng 50–80 lệnh), riêng phần chờ đã mất khoảng 3–4 phút.
- **Khi cả team dùng thật** nên chuyển sang S0 (trả theo ký tự, mặc định 30 lệnh/giây), rồi tăng `UALOC_AZURE_MAX_PER_MIN`. Theo tài liệu của Microsoft, việc chuyển gói có thể mất vài giờ.
- Nếu muốn giữ gói F0 lâu dài, có thể giảm số lệnh bằng cách gộp nhiều câu vào một lệnh SSML rồi cắt theo khoảng lặng. Phần này chưa làm.

**Chi phí khi trả phí** (giá tra ngày 2026-12-04 qua các trang tổng hợp, cần đối chiếu lại với trang giá chính thức):

- **Azure S0:** giọng Neural chuẩn khoảng 15–16 USD cho 1 triệu ký tự. Không có phí cố định; tính như trả từ ký tự đầu tiên.
- **GPT-5.4:** 2,5 USD cho 1 triệu token vào, 15 USD cho 1 triệu token ra.
- **Mức dùng đo ở lần chạy qua web** (lần đầu, chưa có cache), tính cho mỗi bản ngôn ngữ của video 26 giây:
  - khoảng 900 ký tự Azure, khoảng 0,014 USD;
  - khoảng 1.450 token vào và 235 token ra, khoảng 0,007 USD.
- **Tổng:** khoảng **0,02 USD (khoảng 500 đồng) cho một bản ngôn ngữ**. Chạy lại từ cache gần như không tốn gì. Video dài gấp đôi thì tốn gấp đôi.

| Mỗi tháng (5 ngôn ngữ mỗi video) | Ký tự Azure | Azure S0 | GPT | Tổng |
|---|---|---|---|---|
| 100 video (500 bản) | 0,45 triệu | 0 nếu vẫn dùng F0 | khoảng 4 USD | khoảng 4 USD |
| 300 video (1.500 bản) | 1,35 triệu | khoảng 20–22 USD | khoảng 11 USD | khoảng 31–33 USD |
| 1.000 video (5.000 bản) | 4,5 triệu | khoảng 68–72 USD | khoảng 36 USD | khoảng 103–108 USD |

Cloudflare không tốn thêm: tool nằm dưới app Access của ADC, cùng nhóm người dùng (gói Zero Trust miễn phí cho tối đa 50 người).

## 7. Kiến trúc (bản web)

```
Trình duyệt ── HTML từ Jinja2 + CSS/JS thuần (cùng bảng màu, bố cục với ADC web)
     │ HTTPS: adc.manusora.com/chuyen-ngu → Cloudflare Access của ADC → Worker của ADC
     │        → ualoc-origin.manusora.com → Cloudflare Tunnel
cloudflared ── chạy trên PC văn phòng, chỉ kết nối ra ngoài; không mở port nào
     │ http://127.0.0.1:8090
1 process ──── FastAPI: đăng nhập (JWT) · upload · jobs · giọng + nghe thử · người dùng
Python         + 1 luồng worker: lấy job theo thứ tự, chạy ualoc.core.pipeline
     │         (trong 1 job: tối đa 4 ngôn ngữ song song, mỗi ngôn ngữ 3 câu song song)
SQLite (WAL) ─ users, jobs, job_langs (+ lời đã sửa), presets, usage, audit
     │
UALOC_DATA_DIR ─ jobs/<id>/{video gốc, out/, work/, log.txt}, previews/, voice_speeds.json
```

**Một process thay vì tách web và worker:** bộ giới hạn 18 lệnh/phút của gói Azure F0 nằm trong bộ nhớ. Job và nút nghe thử phải dùng chung một bộ giới hạn, nếu không sẽ vượt hạn mức và bị Azure trả lỗi 429. Mỗi lúc chạy một job: các nút thắt (hạn mức Azure, CPU cho bước chép lời) đằng nào cũng dùng chung.

**Máy khởi động lại khi đang chạy job:** job đó tự chạy lại một lần (nhờ cache nên nhanh và gần như không tốn thêm API); nếu bị ngắt lần nữa thì báo lỗi, UA bấm "Chạy lại phần chưa xong".

**SQLite thay cho Postgres:** số người dùng chỉ ở quy mô một team UA. SQLite là một file duy nhất, sao lưu bằng cách copy file, không phải cài thêm dịch vụ nào.

**Dung lượng đĩa:** mỗi video ra nặng gần bằng video gốc vì hình được giữ nguyên (video demo 26 giây nặng 32 MB). Một job 5 ngôn ngữ chiếm khoảng 200 MB; 20 job mỗi ngày giữ 30 ngày thì cần khoảng 120 GB. Vì vậy file zip được tạo lúc tải rồi xoá ngay, và khi ổ còn dưới 30 GB thì job cũ nhất bị xoá sớm.

**Triển khai** lên PC văn phòng: xem [19_ua_localizer_deploy.md](19_ua_localizer_deploy.md). Tóm tắt: Python 3.11 + ffmpeg, chạy bằng Task Scheduler (khởi động cùng Windows, tự chạy lại khi dừng), `cloudflared` làm Windows service.

**Cấu trúc mã:**

```
ualoc/
  core/      # media, audio, asr, separate, languages, calibration, transcreate,
             # tts, fit, mix, naming, pipeline
  server/    # settings, db (SQLite), auth (JWT Cloudflare), voices (danh mục + nghe thử),
             # worker (hàng đợi, khôi phục sau khi khởi động lại, tự xoá file), app (route),
             # templates/, static/
  deploy/    # run_server.ps1, install_task.ps1, update.ps1
  tests/     # 49 test: logic core, pipeline thật trên video nhỏ (ffmpeg thật, TTS/GPT giả),
             # web (đăng nhập, phân quyền, upload, worker, sửa lời, thêm ngôn ngữ, preset, xoá file)
  config.py  # đọc ualoc/.env (giá trị trong file được ưu tiên hơn biến môi trường)
```

### 7.1 Những gì mượn từ code cũ

| Từ code cũ | Đã dùng trong `ualoc` |
|---|---|
| `engine/block_translate.py` | Cách gọi OpenAI Responses API trả JSON |
| `engine/run_transcribe_stage.py` (commit 21956cf) | Tự hạ compute-type cho GPU không hỗ trợ float16 |
| `engine/vocal_separation.py` | Demucs 2 stem |
| `engine/run_align_stage.py`, `run_compact_tts_stage.py` | Thang tốc độ, cắt khoảng lặng, atempo nhiều tầng |
| `engine/run_tts_stage.py` | Cache TTS theo từng câu |
| Bài học ffmpeg từ composite/reel | Luôn dùng `-nostdin`; ghi ra file `.part` rồi mới đổi tên |
| ADC web (`adc-cloud-pipeline/web`) | Kiểm tra JWT Cloudflare, quy tắc khoá người dùng, kiểm tra Origin, bảng màu và bố cục |

## 8. Lộ trình

### Phase 0: Kiểm chứng chất lượng — XONG phần kỹ thuật, chờ team UA nghe

**Lần chạy với Azure thật** (2026-12-04, giọng Azure F0 + GPT-5.4, tắt tiếng gốc), `V55_English_9.mp4` ra 5 ngôn ngữ, file ở `UA Video Demo/localized/`:

| | es-MX | pt-BR | de-DE | ja-JP | vi-VN |
|---|---|---|---|---|---|
| Lấp khung (thấp nhất–trung bình) | 83–91% | 82–89% | 86–91% | 86–90% | 84–90% |
| Câu phải đọc nhanh hơn | 1/8, 1,15× | 0/8 | 0/8 | 0/8 | 2/8, 1,12× |
| Lệnh / ký tự Azure | 13 / 635 | 10 / 484 | 11 / 518 | 11 / 179 | 13 / 610 |
| Độ dài lệch so với bản gốc | 0 ms | 0 ms | 0 ms | 0 ms | 0 ms |

Cả lô mất khoảng 3 phút, phần lớn là chờ hạn mức 18 lệnh/phút của gói F0.

**Lần chạy qua web** (cùng video, es-MX + vi-VN, có ghi chú văn phong): 1 phút 46 giây từ lúc tải lên tới lúc xong, gồm 16 giây chép lời. Lời tiếng Việt đã xưng "mình", gọi "bạn". es-MX có một câu ngắn ("Mira cómo.") chỉ lấp 66% khung; web gắn nhãn "Nên nghe lại" và tô vàng câu đó.

**Các lần chạy trước bằng Edge** (giọng Neural giống Azure, trước khi có key):

Diễn biến qua 3 lần chạy, tính theo mức lấp khung (thấp nhất–trung bình):

| | es-MX | pt-BR | de-DE | ja-JP | vi-VN |
|---|---|---|---|---|---|
| ① Kịch bản Claude viết tay, ước lượng tốc độ cũ | 71–78% | 70–80% | 85–89% | 72–90% | 67–81% |
| ② GPT, yêu cầu "tối đa X" | 79–90% | 70–82% | 86–90% | 56–78% | 76–84% |
| ③ GPT, `target_chars` + vòng viết đầy đặn hơn | **82–91%** | **82–89%** | **85–95%** | **85–90%** | Edge chặn |
| ③ Câu phải đọc nhanh hơn | 2/8, tối đa 1,15× | 0/8 | 3/8, tối đa 1,12× | 0/8 | |
| ③ Câu được viết đầy đặn hơn / rút gọn | 1 / 0 | 4 / 1 | 0 / 0 | 2 / 0 | |
| Độ dài lệch so với bản gốc | 0 ms | 0 ms | 0 ms | 0 ms | 0 ms |

Kịch bản GPT viết nghe tự nhiên, kiểu nói của người bản xứ, ví dụ "Descárgala ahorita y ponte a ver mis videos." hay "再生する前にドア閉めて音量も下げるの忘れないで". Xem từng câu trong `UA Video Demo/localized/.work/V55_English_9/<giọng>/lines.json`.

**Thời gian chạy** (đo trên laptop này trong lúc một ứng dụng khác giữ CPU ở mức 100%, nên chưa phản ánh server):

| Bước | Thời gian |
|---|---|
| Chép lời (model `small`, CPU) | 15 s khi máy rảnh, 49 s khi máy bận |
| Tách nhạc nền (Demucs, CPU) | khoảng 85 s; video demo không cần bước này |
| Mỗi ngôn ngữ | GPT + TTS + khớp thời lượng 12–40 s (Edge), trộn + xuất khoảng 2,5 s |
| Cả 4–5 ngôn ngữ | khoảng 60–120 s lần đầu; 22 s khi chạy lại nhờ cache |

**Khối lượng mỗi ngôn ngữ** (video 26 giây):

- Kịch bản 140–410 ký tự; 9–16 lệnh TTS.
- GPT: 2–3 lệnh (viết kịch bản, viết đầy đặn hơn, rút gọn nếu cần), mỗi lệnh vài trăm token.
- Chi phí GPT và Azure TTS cho một video gần như không đáng kể.

**Tiêu chí:**

- [x] Độ dài video đầu ra bằng bản gốc (±40 ms): lệch 0 ms ở mọi ngôn ngữ.
- [x] Ít nhất 90% câu có tốc độ ≤ 1,15×, không câu nào vượt 1,25×: cao nhất 1,15×.
- [x] Nhận ra video không có nhạc nền và bỏ qua Demucs.
- [x] Mức lấp khung trung bình ≥ 85% với kịch bản do GPT viết: 89–95% ở 4/4 ngôn ngữ đã chạy xong.
- [x] Chạy với giọng Azure thật, gồm cả tiếng Việt: lấp khung trung bình 89–91%, cao nhất 1,15×.
- [ ] ~~Thử với một video có nhạc nền~~: tạm hoãn, vì đã chốt tắt toàn bộ tiếng gốc.
- [ ] Team UA nghe và đánh giá "đủ để chạy quảng cáo" cho ít nhất 4/5 ngôn ngữ.
- [ ] Đo thời gian chạy trên đúng máy sẽ làm server.

### Phase 1: Hoàn thiện core

- Test tích hợp với một video mẫu ngắn, dùng TTS và LLM giả lập.
- Gợi ý giọng theo giới tính người nói (ước lượng từ cao độ giọng).
- API nghe thử giọng, có cache file nghe thử.
- Huỷ giữa chừng.
- **Đạt khi:**
  - [ ] Chạy lại không tốn thêm lệnh gọi API nào.
  - [x] Sửa 1 câu thì chỉ câu đó được TTS lại. Đo thật 2026-12-04: sửa 2 câu tiếng Tây Ban Nha → 3 lệnh Azure
    (212 ký tự, gồm một lần đọc nhanh lại), 0 lệnh GPT, xong trong 9 giây.
  - [ ] Một ngôn ngữ lỗi không làm hỏng các ngôn ngữ còn lại (phần này đã có).

### Phase 2: Web MVP + bảo mật — XONG CODE (2026-12-04), chờ đưa lên PC văn phòng

- [x] Đăng nhập qua Cloudflare Access + kiểm tra JWT + bảng người dùng (§4.1); trang Người dùng cho ADMIN (thêm, sửa, khoá, mở), kèm số ký tự Azure đã dùng trong tháng và dung lượng đĩa còn trống.
- [x] Upload có thanh tiến trình; chọn ngôn ngữ và giọng, có nghe thử; tiến độ theo từng ngôn ngữ, trang tự cập nhật; xem thử video; đọc lời thoại từng câu; tải từng file hoặc zip; dừng, chạy lại phần chưa xong, xoá file.
- [x] Nhật ký thao tác, tự xoá file cũ, tự chạy lại job bị ngắt khi máy khởi động lại.
- [x] Script cài lên PC văn phòng (`ualoc/deploy/`), hướng dẫn ở [19_ua_localizer_deploy.md](19_ua_localizer_deploy.md).
- **Đạt khi:**
  - [x] Sau khi user bị khoá, request kế tiếp của họ bị từ chối (403), kể cả link tải lấy từ trước (test `test_login_rules`, `test_admin_user_rules`).
  - [x] Request không có JWT hợp lệ (thiếu, sai `aud`, hết hạn) bị từ chối; thiếu `CF_ACCESS_AUD` thì server không chịu khởi động.
  - [x] Email đã qua Cloudflare nhưng không có trong bảng người dùng chỉ thấy trang "chưa được cấp quyền".
  - [x] UA khác không xem, không tải được job của nhau (trả 404).
  - [x] API key không có trong response hay file JS nào gửi về trình duyệt: key chỉ được đọc ở `core/tts.py` và `core/transcreate.py`, trên server.
  - [ ] Chạy thật trên PC văn phòng qua `adc.manusora.com/chuyen-ngu`, đo thời gian chép lời trên máy đó.
  - [x] Từ lúc thả video vào tới lúc bấm chạy chỉ cần tối đa 3 thao tác, khi đã có preset: chọn preset, thả video, bấm chạy.

### Phase 3: Chỉnh sửa và preset — XONG CODE (2026-12-04)

- [x] **Sửa lời theo ngôn ngữ:**
  - Ở trang job, mở "Lời thoại", bấm "Sửa lời".
  - Mỗi câu có bộ đếm ký tự so với sức chứa của khung. Sức chứa được đo từ bản vừa làm: số ký tự / (độ lấp khung × tốc độ).
  - Bấm lưu thì chỉ ngôn ngữ đó được làm lại.
  - Lời đã sửa được đọc **đúng từng chữ** (`keep_script_text`): câu dài hơn khung được đọc nhanh tới 25%, quá nữa thì nén và đánh dấu, máy không tự rút gọn.
  - Lời đã sửa được lưu trong DB, nên "Chạy lại phần chưa xong" vẫn dùng lời đó.
  - Dừng một lần làm lại thì giữ nguyên video cũ.
- [x] **Thêm ngôn ngữ / đổi giọng** cho job đã xong:
  - Không phải tải video lại; phần chép lời được lấy từ cache.
  - Đổi giọng thì xoá video của giọng cũ và giữ lời đã sửa tay.
  - Tên file vẫn tính theo toàn bộ ngôn ngữ của job (`all_locales`), nên thêm es-ES vào job đã có es-MX không ghi đè file nào.
- [x] **Preset theo app**, dùng chung cả team: bộ giọng, ghi chú văn phong, từ giữ nguyên. Chỉ người tạo hoặc quản trị viên được sửa hay xoá.
- [x] **Nhiều video một lần:**
  - Mỗi video tải lên lần lượt, mỗi video một job.
  - File lỗi được báo riêng, các file còn lại vẫn chạy.
- [x] **Quản trị:**
  - Bảng sử dụng tháng này theo người dùng: job, số bản đã làm (tính cả làm lại), ký tự Azure, token GPT, ước tính USD.
  - Chi phí cộng dồn của từng job, ghi trong bảng `usage`. Lần làm lại cũng được tính, dù kết quả cũ bị ghi đè.
  - Nhật ký ghi thêm các thao tác tải về, sửa lời, thêm ngôn ngữ và preset.
- [x] **Chất lượng:**
  - Câu đã rút gọn mà thành quá ngắn (dưới 80% khung) giờ cũng được viết lại dài hơn một lần. Trước đây câu "Mira cómo." chỉ lấp 66% khung.
  - Lỗi UA tự xử lý được (video không có lời, không có tiếng) hiện bằng tiếng Việt.
- [ ] Team UA dùng thử bộ sửa lời trên video thật và góp ý.

### Phase 4: Nâng cao (tuỳ nhu cầu)

- Lip-sync, chữ cứng trên hình, xuất 4:5 / 1:1, dịch ad copy, đẩy video lên Meta, QC tự động bằng cách nghe lại.

## 9. Còn cần từ anh

- [x] **Key OpenAI:** đã có (2026-12-04), lưu trong `ualoc/.env` (Git bỏ qua file này).
- [x] **Đăng nhập:** công ty không dùng Google Workspace → làm giống ADC web (§4.1).
- [x] **Key Azure Speech** (gói F0): đã có (2026-12-04), trong `ualoc/.env`.
- [x] **Server:** PC văn phòng (cấu hình ở §4).
- [x] **Âm thanh gốc:** tắt toàn bộ, chưa cần tách nhạc nền.
- [x] **Địa chỉ:** gộp vào ADC web, ở `adc.manusora.com/chuyen-ngu`.
- [ ] Làm các bước trong [19_ua_localizer_deploy.md](19_ua_localizer_deploy.md), gồm sửa Worker của ADC (§4.3) và thêm mục menu bên ADC (§4.4).
- [ ] Khoảng **bao nhiêu UA** và bao nhiêu video mỗi ngày, để biết khi nào cần lên Azure S0.
- [ ] Team UA nghe thử 5 video demo và cho ý kiến.
