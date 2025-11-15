# file: merge_srt.py (Phiên bản viết lại cuối cùng để tránh AttributeError)
import os
import argparse
import sys
from tqdm import tqdm
import pysrt

def merge_srts(input_dir, output_file):
    if not os.path.isdir(input_dir):
        print(f"Lỗi: Thư mục đầu vào '{input_dir}' không tồn tại.", file=sys.stderr)
        sys.exit(1)

    srt_files = sorted([f for f in os.listdir(input_dir) if f.endswith(".srt")])
    
    if not srt_files:
        print(f"Không tìm thấy file .srt nào trong thư mục '{input_dir}'")
        return

    print(f"Tìm thấy {len(srt_files)} file trong '{input_dir}' để ghép. Bắt đầu quá trình...")

    # <<< THAY ĐỔI LOGIC CỐT LÕI >>>
    # 1. Tạo một đối tượng SrtFile trống nhưng hợp lệ ngay từ đầu.
    final_subs = pysrt.from_string('')

    # 2. Lặp qua TẤT CẢ các file chunk và nối trực tiếp vào đối tượng chính.
    for filename in tqdm(srt_files, desc="Đang đọc các file chunk", unit="file", ncols=100):
        filepath = os.path.join(input_dir, filename)
        try:
            current_subs = pysrt.open(filepath, encoding='utf-8-sig')
            if current_subs:
                final_subs.extend(current_subs)
        except Exception as e:
            tqdm.write(f"Lỗi khi xử lý file '{filename}': {e}")
            continue

    # 3. Sắp xếp lại toàn bộ phụ đề trong đối tượng chính.
    print("Đang sắp xếp lại toàn bộ phụ đề...")
    final_subs.sort(key=lambda sub: sub.start)

    # 4. Đánh số lại chỉ số (index) một cách tuần tự.
    print("Đang đánh số lại chỉ số...")
    for i, sub in enumerate(final_subs):
        sub.index = i + 1
            
    try:
        # 5. Lưu trực tiếp đối tượng đã được xây dựng và xử lý.
        final_subs.save(output_file, encoding='utf-8')
        print(f"\nGhép file hoàn tất! File kết quả đã được lưu tại: '{output_file}'")
    except Exception as e:
        print(f"\nLỗi khi lưu file cuối cùng: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Ghép nhiều file SRT đã dịch thành một file duy nhất.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    
    parser.add_argument(
        "-i", "--input_dir", 
        default="srt_translated_chunks",
        help="Thư mục chứa các file SRT đã dịch cần ghép.\n(Mặc định: srt_translated_chunks)"
    )
    parser.add_argument(
        "-o", "--output_file", 
        default="final_translation.srt",
        help="Tên file SRT đầu ra cuối cùng.\n(Mặc định: final_translation.srt)"
    )
    
    args = parser.parse_args()
    merge_srts(args.input_dir, args.output_file)