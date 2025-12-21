# Kế hoạch triển khai đầy đủ (Proxypal + OpenAI Compatible + Rich + i18n)

Mục tiêu: nâng cấp hệ thống dịch phụ đề để **dịch phim dài ổn định**, **resume tốt**, **tự phát hiện model từ server Proxypal**, **chống lỗi format của LLM**, **tăng chất lượng ngữ cảnh**, và **UI CLI đẹp + trực quan bằng Rich**, đồng thời **giữ cả OpenAI Compatible + Gemini**.

> Ghi chú Proxypal: truy cập `http://localhost:8317/v1/models` trả về `Missing API key`, nên endpoint có tồn tại và yêu cầu auth. Ta sẽ implement auto-detect auth (Bearer rồi fallback x-api-key) và cho phép override.

## Phạm vi thay đổi

- Nâng cấp engine OpenAI-compatible: `openai_compatible_srt_translator.py`
- Nâng cấp CLI + lệnh mới `models` / `doctor`: `cli.py`
- Nâng cấp i18n cho message mới: `i18n.py`
- Bổ sung key cấu hình mới: `app_config.py` + `subtitle_translator_config.json`
- Đồng bộ README (tiếng Anh) và tài liệu tính năng: `README.md`

## Các đề xuất sẽ triển khai (đầy đủ)

### 1) Resume thật sự bên trong 1 chunk (checkpoint)

Vấn đề: một chunk có thể cần nhiều request nội bộ. Nếu crash giữa chừng, chunk đó phải dịch lại từ đầu.

Giải pháp:
- Thêm cơ chế checkpoint theo batch/segment trong `openai_compatible_srt_translator.py`.
- Mỗi batch dịch xong sẽ ghi checkpoint (JSON) cạnh output chunk.
- Khi chạy lại, nếu checkpoint tồn tại sẽ load và skip phần đã dịch.
- Tránh skip nhầm chunk chưa hoàn thành: dùng marker `.done` hoặc trường `complete=true` trong checkpoint để xác định chunk hoàn tất.

Kết quả mong muốn:
- Crash giữa chừng vẫn resume đúng vị trí.

### 2) Chống lỗi format marker (repair + fallback)

Vấn đề: LLM đôi khi trả về thiếu marker hoặc format lạc.

Giải pháp:
- Khi parse marker fail: retry với prompt repair (đưa output lỗi vào và yêu cầu trả ra đúng format marker).
- Nếu vẫn fail: fallback “safe mode” dịch từng segment (chậm hơn nhưng không lệch dòng).

Kết quả mong muốn:
- Giảm tối đa việc dừng job vì lỗi format.

### 3) Tự lấy danh sách model từ Proxypal (nếu hỗ trợ)

Giải pháp:
- Thêm lệnh `models` trong `cli.py`:
  - Gọi `GET {base_url}/v1/models`.
  - Auto-detect auth header: thử `Authorization: Bearer <key>` trước, nếu 401/403 thì thử `x-api-key: <key>`.
  - Hiển thị kết quả bằng Rich Table.
- Tùy chọn: cho user chọn 1 model từ list và tự ghi vào config.

Kết quả mong muốn:
- Không phải đoán tên model thủ công.

### 4) Preserve tags / protected patterns (bảo toàn chuỗi không nên dịch)

Giải pháp:
- Pre-process thay các pattern cần bảo toàn bằng placeholder (ví dụ `[[[KEEP_0]]]`) trước khi gửi LLM.
- Post-process thay lại placeholder về chuỗi gốc sau khi nhận bản dịch.
- Cho phép cấu hình pattern list + bật/tắt.

Kết quả mong muốn:
- Giảm lỗi dịch hỏng tag/placeholder.

### 5) Context window (tăng chất lượng ngữ cảnh)

Giải pháp:
- Khi dịch 1 batch, thêm N câu trước/sau (không dịch) làm context.
- Tách rõ “context-only” và “to-translate” trong prompt.
- Cho phép cấu hình `context_before/context_after`.

Kết quả mong muốn:
- Giảm lệch đại từ, giảm dịch sai câu mơ hồ.

### 6) Lệnh `doctor` kiểm tra hệ thống

Giải pháp:
- Thêm `doctor` trong `cli.py`:
  - In bảng config + kiểm tra thiếu key quan trọng.
  - Ping `GET /v1/models` (dùng auto-detect auth) và hiển thị kết quả.
  - (Optional) gửi 1 request chat nhỏ để test latency.
- Output Rich Panel/Table.

Kết quả mong muốn:
- Dễ chẩn đoán vì sao không chạy.

### 7) UI CLI nâng cấp bằng Rich

Giải pháp:
- `quick`: progress bar Rich + log gọn + Panel tổng quan job.
- `models` / `doctor`: Rich Table/Panel.
- Giữ fallback (nếu thiếu Rich) nhưng mặc định ưu tiên Rich.

### 8) i18n đầy đủ EN/VI

Giải pháp:
- Mở rộng catalog message trong `i18n.py` cho các lệnh mới `models/doctor` và thông báo mới.
- Lưu `language` trong config.

## Cấu hình dự kiến bổ sung

Trong `subtitle_translator_config.json`:

- `language`: `en` | `vi`
- `target_language`: mặc định ngôn ngữ đích
- `context_before`: số câu trước (int)
- `context_after`: số câu sau (int)
- `preserve_tags`: true/false
- `protected_patterns`: list[str] (regex strings)
- `auth_mode`: `auto` | `bearer` | `x-api-key` | `custom`
- `auth_header`: string (khi custom, ví dụ `X-ProxyPal-Key`)
- `auth_prefix`: string (khi custom, ví dụ `Bearer `)

## Rủi ro / điểm cần xác nhận

- Proxypal có thể yêu cầu header name khác. Kế hoạch xử lý: `auth_mode=auto` thử Bearer rồi x-api-key; nếu vẫn fail thì user set `auth_mode=custom` + `auth_header/auth_prefix`.
- Không phải server OpenAI-compatible nào cũng hỗ trợ `/v1/models`. CLI sẽ handle graceful.
- Gemini provider: repo hiện chưa có `gemini_srt_translator.py` nên nhánh Gemini sẽ được giữ trong UI/config, nhưng nếu thiếu module thì sẽ báo hướng dẫn cài đặt.

## Tiêu chí hoàn thành

- `quick` dịch phim dài ổn định, có progress + resume.
- Crash giữa chừng có thể chạy lại và tiếp tục (không dịch lại toàn bộ).
- `models` liệt kê được model (nếu Proxypal hỗ trợ).
- `doctor` chẩn đoán config + endpoint.
- i18n EN/VI hoạt động.
