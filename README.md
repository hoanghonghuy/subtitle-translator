# Subtitle Translator Toolkit

Bộ công cụ dòng lệnh hỗ trợ dịch, ghép và lồng tiếng phụ đề SRT bằng cách kết hợp các script nhỏ:

- `split_srt.py`: chia tệp SRT lớn thành nhiều phần nhỏ.
- `translate_app.py`: dịch từng tệp SRT sang ngôn ngữ đích thông qua Google Gemini API.
- `smart_batch_translator.py`: tự động gọi `translate_app.py` theo từng chunk, xử lý giới hạn RPM cho từng model.
- `merge_srt.py`: ghép các file phụ đề đã dịch thành một tệp duy nhất và đánh số lại chỉ mục.
- `dub_video.py`: tạo bản lồng tiếng tiếng Việt từ SRT đã dịch rồi ghép vào video gốc.

> ⚠️ **Lưu ý:** Repo hiện chưa cung cấp mô-đun `gemini_srt_translator.py`. Bạn cần bổ sung mô-đun này (hoặc thay đổi import trong `translate_app.py`) để thực sự gọi được API Gemini.

## Yêu cầu hệ thống

- Python 3.10+
- Các thư viện bên thứ ba (cài đặt qua `pip install -r requirements.txt` sau khi tự tạo file phù hợp):
  - `tqdm`, `pysrt`, `gTTS`, `pydub`, `moviepy`
  - SDK Google Generative AI hoặc giải pháp bạn sử dụng cho Gemini
- FFmpeg (bắt buộc cho `moviepy` và xử lý âm thanh)

## Thiết lập

1. Tạo môi trường ảo:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. Cài đặt các thư viện cần thiết (hãy chuẩn bị `requirements.txt` của riêng bạn hoặc chạy `pip install tqdm pysrt gTTS pydub moviepy google-generativeai`).
3. Đặt API key Gemini vào `api_keys.txt` (mỗi dòng một key). `smart_batch_translator.py` hiện chỉ dùng dòng đầu tiên.
4. Chuẩn bị tệp phụ đề gốc (`.srt`) và video (nếu cần lồng tiếng).

## Quy trình sử dụng đề xuất

1. **Chia phụ đề lớn**
   ```bash
   python split_srt.py input.srt -o srt_chunks -l 2000
   ```
2. **Dịch hàng loạt**
   ```bash
   python smart_batch_translator.py
   ```
   Script sẽ đọc lần lượt các file trong `srt_chunks/`, gọi `translate_app.py` để dịch và lưu kết quả vào `srt_translated_chunks/`.
3. **Ghép phụ đề đã dịch**
   ```bash
   python merge_srt.py -i srt_translated_chunks -o final_translation.srt
   ```
4. **Tạo video lồng tiếng (tùy chọn)**
   ```bash
   python dub_video.py input_video.mp4 final_translation.srt -o video_dubbed.mp4 -k -20
   ```

## Tuỳ chọn CLI chính

| Script | Tham số chính | Mô tả |
| ------ | ------------- | ----- |
| `split_srt.py` | `input_file`, `-o/--output_dir`, `-l/--lines` | Chia file SRT thành nhiều chunk gần đúng số dòng.| 
| `translate_app.py` | `input_file`, `target_language`, `--api-key`, `--model`, `-o/--output_file`, `-d/--description`, `-v/--video_file` | Thiết lập môi trường dịch cho một file SRT. |
| `smart_batch_translator.py` | cấu hình trong file (SOURCE_DIR, TARGET_DIR, MODELS, TARGET_LANGUAGE) | Dịch tuần tự toàn bộ chunk, retry khi gặp lỗi quota. |
| `merge_srt.py` | `-i/--input_dir`, `-o/--output_file` | Ghép các file SRT đã dịch và đánh số lại. |
| `dub_video.py` | `video_file`, `srt_file`, `-o/--output_file`, `-k/--keep-original-level` | Tạo bản lồng tiếng tiếng Việt và ghép vào video. |

## Ghi chú tối ưu

- Cân nhắc bổ sung cơ chế quay vòng nhiều API key, resume tiến trình và xử lý song song trong `smart_batch_translator.py`.
- `split_srt.py` chỉ chia theo số dòng; nếu muốn chính xác hơn, hãy cập nhật để chia theo thời lượng hoặc cấu trúc SRT.
- `dub_video.py` sử dụng gTTS nên có thể chậm và lệ thuộc Internet; hãy thay bằng TTS nội bộ nếu cần tốc độ cao.

## Giấy phép

Chưa có thông tin giấy phép. Hãy bổ sung trước khi phát hành công khai.
