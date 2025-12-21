# file: split_srt.py
import argparse
import os
import sys

import i18n


def _ensure_utf8_console() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def split_srt(input_file, output_dir, lines_per_chunk):
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(i18n.t("split_file_not_found", path=input_file), file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(i18n.t("split_read_error", path=input_file, err=e), file=sys.stderr)
        sys.exit(1)

    chunk_number = 1
    current_chunk_lines = []
    line_count = 0

    for line in lines:
        current_chunk_lines.append(line)
        line_count += 1

        if line.strip() == "" and line_count >= lines_per_chunk:
            output_filename = os.path.join(output_dir, f"chunk_{chunk_number:03d}.srt")
            with open(output_filename, "w", encoding="utf-8") as chunk_file:
                chunk_file.writelines(current_chunk_lines)

            print(i18n.t("split_created", path=output_filename))

            chunk_number += 1
            current_chunk_lines = []
            line_count = 0

    if current_chunk_lines:
        output_filename = os.path.join(output_dir, f"chunk_{chunk_number:03d}.srt")
        with open(output_filename, "w", encoding="utf-8") as chunk_file:
            chunk_file.writelines(current_chunk_lines)
        print(i18n.t("split_created", path=output_filename))

    print(i18n.t("split_done", count=chunk_number, dir=output_dir))


if __name__ == "__main__":
    _ensure_utf8_console()

    parser = argparse.ArgumentParser(description="Split a large SRT into smaller chunks.")
    parser.add_argument("input_file", help="Path to the input .srt file.")
    parser.add_argument(
        "-o", "--output_dir", default="srt_chunks", help="Output directory."
    )
    parser.add_argument(
        "-l", "--lines", type=int, default=2000, help="Approx lines per chunk."
    )

    args = parser.parse_args()
    split_srt(args.input_file, args.output_dir, args.lines)
