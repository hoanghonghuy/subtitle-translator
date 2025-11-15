# file: smart_batch_translator.py (Phiên bản cuối cùng, tinh chỉnh giao diện)
import os
import subprocess
import time
import sys
from tqdm import tqdm

# --- CẤU HÌNH ---
SOURCE_DIR = "srt_chunks"
TARGET_DIR = "srt_translated_chunks"
TARGET_LANGUAGE = "Vietnamese"
API_KEYS_FILE = "api_keys.txt"

# Danh sách chính xác các model và RPM bạn cung cấp
MODELS = [
    {'name': 'gemini-2.5-flash',     'rpm': 10},
    {'name': 'gemini-2.0-flash',     'rpm': 15},
    {'name': 'gemini-2.5-flash-lite','rpm': 15},
]

def get_api_key():
    """Đọc API key đầu tiên từ file api_keys.txt."""
    try:
        with open(API_KEYS_FILE, 'r', encoding='utf-8') as f:
            keys = [line.strip() for line in f if line.strip()]
            if not keys:
                print(f"Lỗi: File '{API_KEYS_FILE}' trống hoặc không tồn tại.", file=sys.stderr)
                return None
            return keys[0]
    except FileNotFoundError:
        print(f"Lỗi: Không tìm thấy file '{API_KEYS_FILE}'.", file=sys.stderr)
        return None

def smart_batch_translate():
    api_key = get_api_key()
    if not api_key:
        sys.exit(1)
    
    print(f"Sử dụng API Key bắt đầu bằng: {api_key[:8]}...")

    if not os.path.exists(TARGET_DIR):
        os.makedirs(TARGET_DIR)

    srt_files = sorted([f for f in os.listdir(SOURCE_DIR) if f.endswith(".srt")])
    if not srt_files:
        print(f"Không tìm thấy file .srt nào trong thư mục '{SOURCE_DIR}'")
        return

    print(f"Tìm thấy {len(srt_files)} file chunk để dịch. Bắt đầu quá trình...")

    process_env = os.environ.copy()
    process_env["PYTHONUTF8"] = "1"

    for filename in tqdm(srt_files, desc="Tiến trình tổng thể", unit="file", ncols=100, leave=True):
        input_path = os.path.join(SOURCE_DIR, filename)
        output_path = os.path.join(TARGET_DIR, filename)

        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            tqdm.write(f"'{filename}' đã được dịch hoàn chỉnh. Bỏ qua.")
            continue

        if os.path.exists(output_path) and os.path.getsize(output_path) == 0:
            tqdm.write(f"Phát hiện file dịch dở '{filename}' bị rỗng. Xóa để dịch lại từ đầu.")
            os.remove(output_path)

        tqdm.write("-" * 60)
        tqdm.write(f"Bắt đầu dịch file: {filename}")

        translated_successfully = False
        model_index = 0
        
        while not translated_successfully and model_index < len(MODELS):
            current_model = MODELS[model_index]
            model_name = current_model['name']
            model_rpm = current_model['rpm']
            delay_needed = (60 / model_rpm) + 1

            tqdm.write(f"-> Đang thử với model: '{model_name}' (RPM: {model_rpm})")
            
            # <<< THAY ĐỔI: THÊM DÒNG TRỐNG ĐỂ TRÁNH XUNG ĐỘT PROGRESS BAR >>>
            tqdm.write("") # In ra một dòng trống

            try:
                command = [
                    sys.executable, "translate_app.py",
                    input_path, TARGET_LANGUAGE,
                    "--api-key", api_key,
                    "--model", model_name,
                    "-o", output_path
                ]
                
                result = subprocess.run(
                    command, stdout=None, stderr=subprocess.PIPE, encoding='utf-8', env=process_env
                )

                if result.returncode == 0:
                    tqdm.write(f"\nDịch thành công file '{filename}' bằng model '{model_name}'.")
                    translated_successfully = True
                else:
                    error_output = result.stderr.lower()
                    if "429" in error_output or "resource has been exhausted" in error_output or "quota" in error_output:
                        tqdm.write(f"\nCảnh báo: Model '{model_name}' đã hết hạn ngạch (quota). Chuyển sang model tiếp theo...")
                        model_index += 1
                    else:
                        tqdm.write(f"\nLỗi nghiêm trọng khi dịch '{filename}':", file=sys.stderr)
                        tqdm.write(result.stderr, file=sys.stderr)
                        sys.exit(1)

            except Exception as e:
                tqdm.write(f"\nLỗi không xác định khi chạy subprocess: {e}", file=sys.stderr)
                sys.exit(1)
        
        if not translated_successfully:
            tqdm.write("\n" + "="*60)
            tqdm.write("!!! CẢNH BÁO: TẤT CẢ CÁC MODEL ĐỀU ĐÃ HẾT HẠN NGẠCH !!!")
            tqdm.write(f"Quá trình đã dừng lại ở file: {filename}")
            tqdm.write(f"Hành động: Mở file '{API_KEYS_FILE}', xóa dòng đầu tiên và chạy lại kịch bản này.")
            tqdm.write("="*60)
            sys.exit(1)

        tqdm.write(f"Đang nghỉ {delay_needed:.1f} giây để tránh chạm giới hạn RPM...")
        time.sleep(delay_needed)

    print("-" * 60)
    print("ĐÃ HOÀN TẤT TOÀN BỘ QUÁ TRÌNH DỊCH!")

if __name__ == "__main__":
    smart_batch_translate()