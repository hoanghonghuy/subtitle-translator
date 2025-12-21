# file: merge_srt.py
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


def merge_srts(input_dir, output_file):
    try:
        import pysrt
    except Exception as exc:
        raise RuntimeError("Missing dependency 'pysrt'. Install: pip install pysrt") from exc

    try:
        from tqdm import tqdm
    except Exception as exc:
        raise RuntimeError("Missing dependency 'tqdm'. Install: pip install tqdm") from exc

    if not os.path.isdir(input_dir):
        print(f"Error: input dir does not exist: '{input_dir}'", file=sys.stderr)
        sys.exit(1)

    srt_files = sorted([f for f in os.listdir(input_dir) if f.endswith(".srt")])

    if not srt_files:
        print(i18n.t("merge_no_srt", dir=input_dir))
        return

    print(i18n.t("merge_found", count=len(srt_files), dir=input_dir))

    final_subs = pysrt.from_string("")

    for filename in tqdm(srt_files, desc="Reading chunks", unit="file", ncols=100):
        filepath = os.path.join(input_dir, filename)
        try:
            current_subs = pysrt.open(filepath, encoding="utf-8-sig")
            if current_subs:
                final_subs.extend(current_subs)
        except Exception as e:
            tqdm.write(i18n.t("merge_error_processing", name=filename, err=e))
            continue

    print(i18n.t("merge_sorting"))
    final_subs.sort(key=lambda sub: sub.start)

    print(i18n.t("merge_renumber"))
    for i, sub in enumerate(final_subs):
        sub.index = i + 1

    try:
        final_subs.save(output_file, encoding="utf-8")
        print(i18n.t("merge_done", path=output_file))
    except Exception as e:
        print(i18n.t("merge_error_saving", err=e))


if __name__ == "__main__":
    _ensure_utf8_console()

    parser = argparse.ArgumentParser(
        description="Merge multiple translated SRT files into a single SRT.",
        formatter_class=argparse.RawTextHelpFormatter,
    )

    parser.add_argument(
        "-i",
        "--input_dir",
        default="srt_translated_chunks",
        help="Input directory containing translated chunks.",
    )
    parser.add_argument(
        "-o",
        "--output_file",
        default="final_translation.srt",
        help="Output .srt filename.",
    )

    args = parser.parse_args()
    merge_srts(args.input_dir, args.output_file)
