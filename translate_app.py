# file: translate_app.py
import argparse
import os
import sys
import gemini_srt_translator as gst

def main():
    parser = argparse.ArgumentParser(
        description="Ứng dụng CLI dịch phụ đề SRT bằng Google Gemini.",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("input_file", help="Đường dẫn đến file phụ đề .srt cần dịch.")
    parser.add_argument("target_language", help="Ngôn ngữ đích (ví dụ: 'Vietnamese').")
    parser.add_argument("--api-key", required=True, help="Google Gemini API Key.")
    parser.add_argument("--model", help="Tên model Gemini cần sử dụng (ví dụ: 'gemini-1.5-flash').")
    parser.add_argument("-o", "--output_file", help="Tên file đầu ra.")
    parser.add_argument("-d", "--description", help="Mô tả ngữ cảnh cho video.")
    parser.add_argument("-v", "--video_file", help="Đường dẫn đến file video để lấy ngữ cảnh âm thanh.")

    args = parser.parse_args()

    try:
        gst.gemini_api_key = args.api_key
        gst.input_file = args.input_file
        gst.target_language = args.target_language
        
        if args.output_file:
            gst.output_file = args.output_file
        if args.description:
            gst.description = args.description
        if args.video_file:
            gst.video_file = args.video_file
            gst.extract_audio = True
        
        if args.model:
            gst.model = args.model
            # In ra để kịch bản cha có thể ghi log nếu cần
            print(f"Sử dụng model: {args.model}")

        gst.translate()

    except Exception as e:
        print(f"Lỗi trong translate_app: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()