# file: translate_app.py
import argparse
import sys
from types import ModuleType

import app_config


def _ensure_utf8_console() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _set_if_present(module: ModuleType, name: str, value) -> None:
    if value is None:
        return
    if hasattr(module, name):
        setattr(module, name, value)


def _load_translator(provider: str) -> ModuleType:
    if provider == "openai-compatible":
        import openai_compatible_srt_translator as translator

        return translator

    if provider == "gemini":
        try:
            import gemini_srt_translator as translator
        except ImportError:
            # Fallback or check if file exists in src/
            try:
                import src.gemini_srt_translator as translator
            except ImportError:
                 # Last resort: try adding src to path if not there
                 if "src" not in sys.path:
                      sys.path.append("src")
                 import gemini_srt_translator as translator
        
        return translator

    raise ValueError(f"Invalid provider: {provider}")


def main():
    parser = argparse.ArgumentParser(
        description="Translate an SRT file (Gemini or OpenAI-compatible endpoint).",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("input_file", help="Path to the input .srt file.")
    parser.add_argument("target_language", help="Target language (e.g. Vietnamese).")

    parser.add_argument(
        "--provider",
        choices=["gemini", "openai-compatible"],
        default=None,
        help="Translation backend (defaults to config).",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="API key (defaults to config).",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="OpenAI-compatible base URL (defaults to config).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name (defaults to config).",
    )

    parser.add_argument("-o", "--output_file", help="Output .srt path.")
    parser.add_argument("-d", "--description", help="Optional extra context.")
    parser.add_argument("-v", "--video_file", help="Optional video file path.")

    args = parser.parse_args()

    try:
        cfg = app_config.load_config()

        provider = args.provider or cfg.get("provider") or "gemini"
        api_key = args.api_key or cfg.get("api_key")
        base_url = args.base_url or cfg.get("base_url")
        model = args.model or cfg.get("model")

        translator = _load_translator(provider)

        if provider == "gemini":
            if not api_key:
                raise RuntimeError(
                    "Missing API key for provider 'gemini'. Pass --api-key or set it in config."
                )
            _set_if_present(translator, "gemini_api_key", api_key)
        else:
            _set_if_present(translator, "api_key", api_key)
            _set_if_present(translator, "base_url", base_url)

        _set_if_present(translator, "input_file", args.input_file)
        _set_if_present(translator, "target_language", args.target_language)
        _set_if_present(translator, "output_file", args.output_file)
        _set_if_present(translator, "description", args.description)

        if args.video_file:
            _set_if_present(translator, "video_file", args.video_file)
            _set_if_present(translator, "extract_audio", True)

        if model:
            _set_if_present(translator, "model", model)
            print(f"Model: {model}")

        translator.translate()

    except Exception as e:
        print(f"translate_app error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    _ensure_utf8_console()
    main()
