from __future__ import annotations

from typing import Any, Dict

import app_config


_MESSAGES: Dict[str, Dict[str, str]] = {
    "en": {
        "file_picker_opening": "Opening file picker...",
        "file_picker_title": "Select subtitle file (.srt)",
        "no_file_selected": "No file selected.",
        "enter_srt_path": "Enter path to .srt file: ",
        "select_srt_file": "Select .srt file:",
        "choose_number": "Choose number: ",
        "invalid_choice": "Invalid choice, try again.",
        "selected": "Selected: {path}",
        "target_language": "Target language: {lang}",
        "provider": "Provider: {provider}",
        "base_url": "Base URL: {base_url}",
        "model": "Model: {model}",
        "missing_openai_config": "Missing OpenAI-compatible config (base_url/api_key). Use: python cli.py config set ...",
        "split_start": "Splitting into chunks (lines_per_chunk={lines})...",
        "split_using_existing": "Using existing chunks in: {dir}",
        "no_chunks": "No chunk files generated.",
        "translating_chunks": "Translating {count} chunks...",
        "progress": "[{bar}] {i}/{total} {percent}% -> {name}",
        "skip_already_translated": "Skip (already translated): {name}",
        "chunk_failed_retry": "Chunk failed (attempt {attempt}/{max_attempts}): {name}. Retrying in {backoff}s...",
        "chunk_failed": "Translation failed for chunk: {name}",
        "resume_tip": "Tip: re-run quick to resume, or use --reset to start fresh.",
        "merging": "Merging translated chunks...",
        "done_output": "Done. Output: {path}",
        "work_dir_kept": "Work dir kept for resume: {dir}",
        "split_created": "Created: {path}",
        "split_done": "Split done! Created {count} chunk files in '{dir}'.",
        "split_file_not_found": "Error: file not found: '{path}'",
        "split_read_error": "Error reading file '{path}': {err}",
        "merge_no_srt": "No .srt files found in '{dir}'",
        "merge_found": "Found {count} files in '{dir}'. Merging...",
        "merge_sorting": "Sorting subtitles...",
        "merge_renumber": "Renumbering...",
        "merge_done": "Merge done! Output: '{path}'",
        "merge_error_processing": "Error processing '{name}': {err}",
        "merge_error_saving": "Error saving output file: {err}",
        "config_saved": "Saved config:",
        "config_provider": "provider: {value}",
        "config_base_url": "base_url: {value}",
        "config_model": "model: {value}",
        "config_target_language": "target_language: {value}",
        "config_language": "language: {value}",
        "config_api_key": "api_key: {value}",
        "doctor_title": "System Doctor",
        "doctor_checking": "Checking...",
        "doctor_ok": "OK",
        "doctor_fail": "FAIL",
        "doctor_models_title": "Available Models",
        "doctor_no_models": "Could not fetch models.",
        "models_title": "Models",
        "models_error": "Error fetching models: {err}",
    },
    "vi": {
        "file_picker_opening": "Đang mở hộp thoại chọn file...",
        "file_picker_title": "Chọn file phụ đề (.srt)",
        "no_file_selected": "Chưa chọn file.",
        "enter_srt_path": "Nhập đường dẫn tới file .srt: ",
        "select_srt_file": "Chọn file .srt:",
        "choose_number": "Chọn số: ",
        "invalid_choice": "Lựa chọn không hợp lệ, thử lại.",
        "selected": "Đã chọn: {path}",
        "target_language": "Ngôn ngữ đích: {lang}",
        "provider": "Provider: {provider}",
        "base_url": "Base URL: {base_url}",
        "model": "Model: {model}",
        "missing_openai_config": "Thiếu cấu hình OpenAI-compatible (base_url/api_key). Hãy chạy: python cli.py config set ...",
        "split_start": "Đang chia thành các chunk (lines_per_chunk={lines})...",
        "split_using_existing": "Dùng lại các chunk có sẵn trong: {dir}",
        "no_chunks": "Không tạo được chunk nào.",
        "translating_chunks": "Đang dịch {count} chunk...",
        "progress": "[{bar}] {i}/{total} {percent}% -> {name}",
        "skip_already_translated": "Bỏ qua (đã dịch): {name}",
        "chunk_failed_retry": "Chunk lỗi (lần {attempt}/{max_attempts}): {name}. Thử lại sau {backoff}s...",
        "chunk_failed": "Dịch thất bại chunk: {name}",
        "resume_tip": "Mẹo: chạy lại quick để tiếp tục, hoặc dùng --reset để làm lại từ đầu.",
        "merging": "Đang ghép các chunk đã dịch...",
        "done_output": "Xong. File kết quả: {path}",
        "work_dir_kept": "Giữ thư mục làm việc để resume: {dir}",
        "split_created": "Đã tạo: {path}",
        "split_done": "Chia xong! Đã tạo {count} file trong '{dir}'.",
        "split_file_not_found": "Lỗi: Không tìm thấy file '{path}'.",
        "split_read_error": "Lỗi khi đọc file '{path}': {err}",
        "merge_no_srt": "Không tìm thấy file .srt nào trong '{dir}'",
        "merge_found": "Tìm thấy {count} file trong '{dir}'. Đang ghép...",
        "merge_sorting": "Đang sắp xếp lại phụ đề...",
        "merge_renumber": "Đang đánh số lại...",
        "merge_done": "Ghép xong! Output: '{path}'",
        "merge_error_processing": "Lỗi xử lý '{name}': {err}",
        "merge_error_saving": "Lỗi lưu file output: {err}",
        "config_saved": "Đã lưu cấu hình:",
        "config_provider": "provider: {value}",
        "config_base_url": "base_url: {value}",
        "config_model": "model: {value}",
        "config_target_language": "target_language: {value}",
        "config_language": "language: {value}",
        "config_api_key": "api_key: {value}",
        "doctor_title": "Kiểm tra hệ thống",
        "doctor_checking": "Đang kiểm tra...",
        "doctor_ok": "OK",
        "doctor_fail": "LỖI",
        "doctor_models_title": "Danh sách Model",
        "doctor_no_models": "Không lấy được danh sách model.",
        "models_title": "Danh sách Model",
        "models_error": "Lỗi lấy danh sách model: {err}",
    },
}


def _normalize_lang(lang: str | None) -> str:
    lang = (lang or "").strip().lower()
    if not lang:
        return "en"
    if lang in {"en", "en-us", "en_us", "english"}:
        return "en"
    if lang in {"vi", "vi-vn", "vi_vn", "vietnamese"}:
        return "vi"
    return lang


def get_lang() -> str:
    cfg = app_config.load_config()
    return _normalize_lang(cfg.get("language") or cfg.get("lang") or "en")


def t(key: str, **kwargs: Any) -> str:
    lang = get_lang()
    table = _MESSAGES.get(lang) or _MESSAGES["en"]
    template = table.get(key) or _MESSAGES["en"].get(key) or key
    try:
        return template.format(**kwargs)
    except Exception:
        return template
