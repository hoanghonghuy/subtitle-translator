# file: split_srt.py
import argparse
import os
import sys

def split_srt(input_file, output_dir, lines_per_chunk):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Lỗi: Không tìm thấy file '{input_file}'. Vui lòng kiểm tra lại đường dẫn.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Lỗi khi đọc file '{input_file}': {e}", file=sys.stderr)
        sys.exit(1)

    chunk_number = 1
    current_chunk_lines = []
    line_count = 0

    for line in lines:
        current_chunk_lines.append(line)
        line_count += 1

        if line.strip() == '' and line_count >= lines_per_chunk:
            output_filename = os.path.join(output_dir, f"chunk_{chunk_number:03d}.srt")
            with open(output_filename, 'w', encoding='utf-8') as chunk_file:
                chunk_file.writelines(current_chunk_lines)
            
            print(f"Đã tạo file: {output_filename}")
            
            chunk_number += 1
            current_chunk_lines = []
            line_count = 0

    if current_chunk_lines:
        output_filename = os.path.join(output_dir, f"chunk_{chunk_number:03d}.srt")
        with open(output_filename, 'w', encoding='utf-8') as chunk_file:
            chunk_file.writelines(current_chunk_lines)
        print(f"Đã tạo file: {output_filename}")

    print(f"\nChia file hoàn tất! Đã tạo {chunk_number} file nhỏ trong thư mục '{output_dir}'.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chia một file SRT lớn thành nhiều file nhỏ.")
    parser.add_argument("input_file", help="Đường dẫn đến file SRT lớn cần chia.")
    parser.add_argument("-o", "--output_dir", default="srt_chunks", help="Thư mục để lưu các file đã chia nhỏ.")
    parser.add_argument("-l", "--lines", type=int, default=2000, help="Số dòng gần đúng cho mỗi file nhỏ.")
    
    args = parser.parse_args()
    split_srt(args.input_file, args.output_dir, args.lines)