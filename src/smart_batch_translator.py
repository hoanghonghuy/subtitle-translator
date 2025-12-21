# file: smart_batch_translator.py
import os
import subprocess
import sys
import time

import app_config


def smart_batch_translate():
    cfg = app_config.load_config()
    provider = cfg.get("provider", "gemini")
    api_key = cfg.get("api_key")
    base_url = cfg.get("base_url")
    model = cfg.get("model")
    target_language = cfg.get("target_language") or "Vietnamese"

    print(f"Provider: {provider}")

    if provider == "gemini" and not api_key:
        print("Missing API key for provider 'gemini'.", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists("srt_translated_chunks"):
        os.makedirs("srt_translated_chunks")

    srt_files = sorted([f for f in os.listdir("srt_chunks") if f.endswith(".srt")])
    if not srt_files:
        print("No .srt files found in 'srt_chunks'", file=sys.stderr)
        return

    process_env = os.environ.copy()
    process_env["PYTHONUTF8"] = "1"
    process_env["PYTHONIOENCODING"] = "utf-8"

    for idx, filename in enumerate(srt_files, start=1):
        input_path = os.path.join("srt_chunks", filename)
        output_path = os.path.join("srt_translated_chunks", filename)

        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            print(f"[{idx}/{len(srt_files)}] Skip: {filename}")
            continue

        command = [
            sys.executable,
            "translate_app.py",
            input_path,
            target_language,
            "--provider",
            provider,
            "-o",
            output_path,
        ]

        if model:
            command.extend(["--model", model])
        if api_key:
            command.extend(["--api-key", api_key])
        if provider == "openai-compatible" and base_url:
            command.extend(["--base-url", base_url])

        print(f"[{idx}/{len(srt_files)}] Translating: {filename}")

        result = subprocess.run(command, env=process_env)
        if result.returncode != 0:
            print(f"Failed: {filename}", file=sys.stderr)
            sys.exit(result.returncode)

        time.sleep(0.2)

    print("Batch translate done.")


if __name__ == "__main__":
    smart_batch_translate()
