# Subtitle Translator Toolkit

A small command-line toolkit to split, translate, and merge SRT subtitles.

## Overview

This repo contains a set of scripts:

- `split_srt.py`: split a large SRT into smaller chunks.
- `translate_app.py`: translate one SRT file (supports Gemini and OpenAI-compatible endpoints).
- `smart_batch_translator.py`: translate all chunk files in a folder.
- `merge_srt.py`: merge translated chunk SRT files back into a single SRT.
- `dub_video.py`: optional: generate Vietnamese TTS from an SRT and mux into a video.

## Requirements

- Python 3.10+
- Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Included in [`requirements.txt`](requirements.txt):
- `rich` (CLI UI)
- `pysrt` (SRT parsing)
- `tqdm` (merge progress)

- FFmpeg (required by `moviepy` if you use `dub_video.py`)

## Configuration

The app stores settings in `subtitle_translator_config.json` (gitignored). You can set:

- `provider`: `openai-compatible` or `gemini`
- `base_url`: e.g. `http://localhost:8317/v1`
- `api_key`: API key string
- `model`: e.g. `qwen3-max`
- `target_language`: e.g. `Vietnamese`
- `language`: UI language for CLI messages: `en` or `vi`

Example:

```bash
python cli.py config set --provider openai-compatible --base-url http://localhost:8317/v1 --api-key proxypal-local
python cli.py config set --model qwen3-max --target-language Vietnamese --language en
```

## One-click workflow (recommended)

Run:

```bash
python cli.py
```

This triggers the “quick” flow:

1. Pick an SRT file
2. Split into chunks
3. Translate each chunk sequentially (with retry + resume)
4. Merge chunks into `<input>_translated.srt`

You can also call it explicitly:

```bash
python cli.py quick
```

Options:

- `--lines 2000`: approximate lines per chunk
- `--output out.srt`: custom output
- `--keep-temp`: keep the temporary working folder
- `--reset`: delete existing working folder and start fresh

## Language / i18n

CLI messages are internationalized via `i18n.py`. To switch UI language:

```bash
python cli.py config set --language vi
python cli.py config set --language en
```

## Notes

- OpenAI-compatible translation uses Chat Completions (`/v1/chat/completions`) and `urllib` to avoid an SDK dependency.
- For long movies, the quick flow is resumable: if a chunk fails mid-way, re-run `python cli.py` to continue.
