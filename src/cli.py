from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Optional

import app_config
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


# --- Rich integration (optional but preferred) ---
try:
    from rich import box
    from rich.align import Align
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import (
        BarColumn,
        Progress,
        SpinnerColumn,
        TaskProgressColumn,
        TextColumn,
        TimeElapsedColumn,
        TimeRemainingColumn,
    )
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.text import Text
    from rich.theme import Theme
    from rich.traceback import install as rich_traceback_install

    _RICH_AVAILABLE = True
    _CONSOLE = Console(
        theme=Theme(
            {
                "info": "cyan",
                "ok": "green",
                "warn": "yellow",
                "err": "bold red",
            }
        )
    )

    try:
        rich_traceback_install(console=_CONSOLE, show_locals=False)
    except Exception:
        pass
except Exception:  # pragma: no cover
    _RICH_AVAILABLE = False
    _CONSOLE = None


def _print(text: str, *, style: Optional[str] = None, error: bool = False) -> None:
    if _RICH_AVAILABLE and _CONSOLE is not None:
        _CONSOLE.print(text, style=style)
        return

    stream = sys.stderr if error else sys.stdout
    stream.write(text + "\n")


def _print_kv(key: str, value: str) -> None:
    if _RICH_AVAILABLE and _CONSOLE is not None:
        _CONSOLE.print(f"[bold]{key}[/bold] {value}")
    else:
        _print(f"{key} {value}")


def _maybe_autodetect_input_file(args: argparse.Namespace) -> int:
    """Allow translate-one to accept a directory (or '.') and auto-pick a single .srt."""

    input_file = getattr(args, "input_file", None)
    if not input_file:
        return 0

    dir_path = None
    if input_file in {".", "auto"}:
        dir_path = "."
    elif os.path.isdir(input_file):
        dir_path = input_file

    if not dir_path:
        return 0

    try:
        candidates = sorted(
            [name for name in os.listdir(dir_path) if name.lower().endswith(".srt")]
        )
    except Exception as exc:
        _print(f"Cannot read directory '{dir_path}': {exc}", error=True)
        return 2

    if len(candidates) == 1:
        resolved = os.path.join(dir_path, candidates[0])
        args.input_file = resolved
        _print(f"Auto-selected SRT: {resolved}")
        return 0

    if len(candidates) == 0:
        _print(f"No .srt found in directory: {dir_path}", error=True)
        return 2

    _print(
        f"Multiple .srt files found in '{dir_path}'. Please specify one explicitly:",
        error=True,
    )
    for name in candidates:
        _print(f"- {name}", error=True)
    return 2


def _pick_srt_file() -> str | None:
    """Pick a .srt file with a dialog when possible (Windows), otherwise console."""

    # Try a file dialog (tkinter).
    try:
        _print(i18n.t("file_picker_opening"))

        import tkinter  # type: ignore
        from tkinter import filedialog  # type: ignore

        root = tkinter.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass

        path = filedialog.askopenfilename(
            title=i18n.t("file_picker_title"),
            filetypes=[("SubRip (*.srt)", "*.srt"), ("All files", "*")],
        )

        try:
            root.destroy()
        except Exception:
            pass

        if path:
            return path
    except Exception:
        pass

    # Fallback: pick from current directory
    candidates = [name for name in os.listdir(".") if name.lower().endswith(".srt")]
    candidates.sort()

    if not candidates:
        if _RICH_AVAILABLE:
            return Prompt.ask(i18n.t("enter_srt_path")).strip() or None
        value = input(i18n.t("enter_srt_path")).strip()
        return value or None

    if len(candidates) == 1:
        _print(f"Auto-selected SRT: {candidates[0]}")
        return candidates[0]

    _print(i18n.t("select_srt_file"))
    for idx, name in enumerate(candidates, start=1):
        _print(f"  {idx}. {name}")

    while True:
        if _RICH_AVAILABLE:
            raw = Prompt.ask(i18n.t("choose_number")).strip()
        else:
            raw = input(i18n.t("choose_number")).strip()
        try:
            choice = int(raw)
        except ValueError:
            choice = 0
        if 1 <= choice <= len(candidates):
            return candidates[choice - 1]
        _print(i18n.t("invalid_choice"))


def run_translate_one(args: argparse.Namespace) -> int:
    rc = _maybe_autodetect_input_file(args)
    if rc != 0:
        return rc

    command = [
        sys.executable,
        "translate_app.py",
        args.input_file,
        args.target_language,
    ]

    if getattr(args, "provider", None):
        command.extend(["--provider", args.provider])

    if getattr(args, "api_key", None):
        command.extend(["--api-key", args.api_key])

    if getattr(args, "base_url", None):
        command.extend(["--base-url", args.base_url])

    if getattr(args, "model", None):
        command.extend(["--model", args.model])

    if getattr(args, "output_file", None):
        command.extend(["-o", args.output_file])

    result = subprocess.run(command)
    return result.returncode


def _default_output_path(input_path: str) -> str:
    root, ext = os.path.splitext(input_path)
    return f"{root}_translated{ext or '.srt'}"


def _make_work_dir(selected_path: str) -> str:
    abs_path = os.path.abspath(selected_path)
    base_name = os.path.splitext(os.path.basename(selected_path))[0]
    safe_base = re.sub(r"[^A-Za-z0-9._-]+", "_", base_name).strip("_") or "srt"
    key = hashlib.md5(abs_path.encode("utf-8", errors="ignore")).hexdigest()[:8]
    return os.path.join(os.getcwd(), f"quick_work_{safe_base}_{key}")


def _quick_translate(
    selected_path: str | None = None,
    *,
    lines_per_chunk: int = 2000,
    keep_temp: bool = False,
    output_file: str | None = None,
    reset: bool = False,
) -> int:
    """One-click full pipeline: pick file -> split -> translate chunks -> merge.

    Resumable: keeps a deterministic work folder per input file.
    """

    cfg = app_config.load_config()

    provider = cfg.get("provider")
    api_key = cfg.get("api_key")
    base_url = cfg.get("base_url")
    model = cfg.get("model")
    target_language = cfg.get("target_language") or "Vietnamese"

    if not selected_path:
        selected_path = _pick_srt_file()

    if not selected_path:
        _print(i18n.t("no_file_selected"), error=True)
        return 2

    if _RICH_AVAILABLE and _CONSOLE is not None:
        header = Text("Subtitle Translator", style="bold")
        meta = Table(box=box.SIMPLE, show_header=False, expand=True)
        meta.add_column("k", style="bold")
        meta.add_column("v")
        meta.add_row("File", selected_path)
        meta.add_row("Target", target_language)
        meta.add_row("Provider", str(provider or ""))
        meta.add_row("Base URL", str(base_url or ""))
        meta.add_row("Model", str(model or ""))
        panel = Panel(
            Align.left(meta),
            title=str(header),
            subtitle=f"lang={i18n.get_lang()}",
            border_style="info",
        )
        _CONSOLE.print(panel)
    else:
        _print(i18n.t("selected", path=selected_path), style="bold" if _RICH_AVAILABLE else None)
        _print(i18n.t("target_language", lang=target_language))
        if provider:
            _print(i18n.t("provider", provider=provider))
        if base_url:
            _print(i18n.t("base_url", base_url=base_url))
        if model:
            _print(i18n.t("model", model=model))

    if provider == "openai-compatible" and (not base_url or not api_key):
        _print(i18n.t("missing_openai_config"), error=True)
        return 2

    work_dir = _make_work_dir(selected_path)
    chunks_dir = os.path.join(work_dir, "srt_chunks")
    translated_dir = os.path.join(work_dir, "srt_translated_chunks")

    if reset and os.path.isdir(work_dir):
        shutil.rmtree(work_dir, ignore_errors=True)

    os.makedirs(chunks_dir, exist_ok=True)
    os.makedirs(translated_dir, exist_ok=True)

    success = False

    try:
        import split_srt

        existing_chunks = [
            name for name in os.listdir(chunks_dir) if name.lower().endswith(".srt")
        ]
        if not existing_chunks:
            _print(i18n.t("split_start", lines=lines_per_chunk), style="cyan" if _RICH_AVAILABLE else None)
            split_srt.split_srt(selected_path, chunks_dir, lines_per_chunk)
        else:
            _print(i18n.t("split_using_existing", dir=chunks_dir), style="cyan" if _RICH_AVAILABLE else None)

        chunk_files = sorted(
            [
                os.path.join(chunks_dir, name)
                for name in os.listdir(chunks_dir)
                if name.lower().endswith(".srt")
            ]
        )
        if not chunk_files:
            _print(i18n.t("no_chunks"), error=True)
            return 2

        total = len(chunk_files)
        _print(i18n.t("translating_chunks", count=total), style="cyan" if _RICH_AVAILABLE else None)

        process_env = os.environ.copy()
        process_env["PYTHONUTF8"] = "1"
        process_env["PYTHONIOENCODING"] = "utf-8"

        def run_chunk(chunk_path: str, out_path: str) -> int:
            cmd = [
                sys.executable,
                "translate_app.py",
                chunk_path,
                target_language,
                "-o",
                out_path,
            ]
            # translate_app loads provider/model/key/base_url from config, so we don't pass them.
            res = subprocess.run(cmd, env=process_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if res.returncode != 0:
                if res.stderr:
                    _print(res.stderr.strip(), error=True)
                elif res.stdout:
                    _print(res.stdout.strip(), error=True)
            return res.returncode

        if _RICH_AVAILABLE and _CONSOLE is not None:
            progress = Progress(
                SpinnerColumn(),
                TextColumn("{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                TimeElapsedColumn(),
                TimeRemainingColumn(),
                console=_CONSOLE,
            )

            with progress:
                task_id = progress.add_task(i18n.t("translating_chunks", count=total), total=total)

                for i, chunk_path in enumerate(chunk_files, start=1):
                    out_path = os.path.join(translated_dir, os.path.basename(chunk_path))
                    name = os.path.basename(chunk_path)

                    if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                        progress.update(task_id, advance=1, description=i18n.t("skip_already_translated", name=name))
                        continue

                    progress.update(task_id, description=f"{i}/{total} {name}")

                    max_attempts = 3
                    rc = 1
                    for attempt in range(1, max_attempts + 1):
                        rc = run_chunk(chunk_path, out_path)
                        if rc == 0:
                            break
                        if attempt < max_attempts:
                            backoff = 2 * attempt
                            _print(
                                i18n.t(
                                    "chunk_failed_retry",
                                    attempt=attempt,
                                    max_attempts=max_attempts,
                                    name=name,
                                    backoff=backoff,
                                ),
                                error=True,
                            )
                            time.sleep(backoff)

                    if rc != 0:
                        _print(i18n.t("chunk_failed", name=name), error=True)
                        _print(i18n.t("resume_tip"), error=True)
                        return rc

                    progress.update(task_id, advance=1)
        else:
            for i, chunk_path in enumerate(chunk_files, start=1):
                out_path = os.path.join(translated_dir, os.path.basename(chunk_path))
                name = os.path.basename(chunk_path)

                percent = int((i - 1) * 100 / max(total, 1))
                bar_len = 20
                filled = int(percent * bar_len / 100)
                bar = "#" * filled + "-" * (bar_len - filled)
                _print(i18n.t("progress", bar=bar, i=i, total=total, percent=percent, name=name))

                if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                    _print(i18n.t("skip_already_translated", name=os.path.basename(out_path)))
                    continue

                max_attempts = 3
                rc = 1
                for attempt in range(1, max_attempts + 1):
                    rc = run_chunk(chunk_path, out_path)
                    if rc == 0:
                        break
                    if attempt < max_attempts:
                        backoff = 2 * attempt
                        _print(
                            i18n.t(
                                "chunk_failed_retry",
                                attempt=attempt,
                                max_attempts=max_attempts,
                                name=name,
                                backoff=backoff,
                            ),
                            error=True,
                        )
                        time.sleep(backoff)

                if rc != 0:
                    _print(i18n.t("chunk_failed", name=name), error=True)
                    _print(i18n.t("resume_tip"), error=True)
                    return rc

        final_output = output_file or _default_output_path(selected_path)

        import merge_srt

        _print(i18n.t("merging"), style="cyan" if _RICH_AVAILABLE else None)
        merge_srt.merge_srts(translated_dir, final_output)
        _print(i18n.t("done_output", path=final_output), style="green" if _RICH_AVAILABLE else None)

        success = True
        return 0

    finally:
        if success and not keep_temp:
            shutil.rmtree(work_dir, ignore_errors=True)
        elif not success:
            _print(i18n.t("work_dir_kept", dir=work_dir), error=True)


def _cmd_quick(args: argparse.Namespace) -> int:
    return _quick_translate(
        getattr(args, "file", None),
        lines_per_chunk=args.lines,
        keep_temp=args.keep_temp,
        output_file=args.output,
        reset=args.reset,
    )


def _cmd_config_show(_args: argparse.Namespace) -> int:
    cfg = app_config.load_config()

    if _RICH_AVAILABLE and _CONSOLE is not None:
        table = Table(title="Config", box=box.SIMPLE)
        table.add_column("Key", style="bold")
        table.add_column("Value")
        table.add_row("provider", str(cfg.get("provider", "")))
        table.add_row("base_url", str(cfg.get("base_url", "")))
        table.add_row("model", str(cfg.get("model", "")))
        table.add_row("target_language", str(cfg.get("target_language", "")))
        table.add_row("language", str(cfg.get("language", "en")))
        table.add_row("api_key", app_config.mask_secret(cfg.get("api_key")))
        _CONSOLE.print(table)
        return 0

    _print_kv("provider:", str(cfg.get("provider", "")))
    _print_kv("base_url:", str(cfg.get("base_url", "")))
    _print_kv("model:", str(cfg.get("model", "")))
    _print_kv("target_language:", str(cfg.get("target_language", "")))
    _print_kv("language:", str(cfg.get("language", "en")))
    _print_kv("api_key:", app_config.mask_secret(cfg.get("api_key")))
    return 0


def _cmd_doctor(_args: argparse.Namespace) -> int:
    cfg = app_config.load_config()
    _print(i18n.t("doctor_title"), style="bold underline" if _RICH_AVAILABLE else None)
    
    # 1. Check Config
    _print("\n[bold]Configuration Check:[/bold]" if _RICH_AVAILABLE else "\nConfiguration Check:")
    _cmd_config_show(_args)

    # 2. Check OpenAI-compatible Endpoint
    provider = cfg.get("provider")
    if provider == "openai-compatible":
        base_url = cfg.get("base_url")
        api_key = cfg.get("api_key")
        
        _print("\n[bold]Endpoint Check (OpenAI-compatible):[/bold]" if _RICH_AVAILABLE else "\nEndpoint Check (OpenAI-compatible):")
        if not base_url:
             _print("  - Base URL: [red]MISSING[/red]" if _RICH_AVAILABLE else "  - Base URL: MISSING", error=True)
        else:
             _print(f"  - Base URL: {base_url}")
             
             # Try listing models
             _print(f"  - {i18n.t('doctor_checking')}")
             try:
                 # Auto-detect auth similar to 'models' command
                 import urllib.request
                 import json
                 
                 url = base_url.rstrip("/") + "/models"
                 req = urllib.request.Request(url, method="GET")
                 
                 # Try Bearer first
                 if api_key:
                     req.add_header("Authorization", f"Bearer {api_key}")
                 
                 try:
                     with urllib.request.urlopen(req, timeout=5) as resp:
                         if resp.status == 200:
                             data = json.loads(resp.read().decode("utf-8"))
                             model_count = len(data.get("data", []))
                             msg = f"  - /v1/models: [green]{i18n.t('doctor_ok')}[/green] (Found {model_count} models)" if _RICH_AVAILABLE else f"  - /v1/models: {i18n.t('doctor_ok')} (Found {model_count} models)"
                             _print(msg)
                 except Exception as e:
                     # Try x-api-key if 401/403 (simplified logic)
                     if "401" in str(e) or "403" in str(e):
                         req = urllib.request.Request(url, method="GET")
                         if api_key:
                             req.add_header("x-api-key", api_key)
                         try:
                             with urllib.request.urlopen(req, timeout=5) as resp:
                                 if resp.status == 200:
                                     data = json.loads(resp.read().decode("utf-8"))
                                     model_count = len(data.get("data", []))
                                     msg = f"  - /v1/models: [green]{i18n.t('doctor_ok')}[/green] (Found {model_count} models, using x-api-key)" if _RICH_AVAILABLE else f"  - /v1/models: {i18n.t('doctor_ok')} (Found {model_count} models, using x-api-key)"
                                     _print(msg)
                         except Exception as e2:
                             msg = f"  - /v1/models: [red]{i18n.t('doctor_fail')}[/red] ({e2})" if _RICH_AVAILABLE else f"  - /v1/models: {i18n.t('doctor_fail')} ({e2})"
                             _print(msg)
                     else:
                         msg = f"  - /v1/models: [red]{i18n.t('doctor_fail')}[/red] ({e})" if _RICH_AVAILABLE else f"  - /v1/models: {i18n.t('doctor_fail')} ({e})"
                         _print(msg)

             except Exception as e:
                 _print(f"  - Connection error: {e}", error=True)

    return 0


def _cmd_models(_args: argparse.Namespace) -> int:
    cfg = app_config.load_config()
    base_url = cfg.get("base_url")
    api_key = cfg.get("api_key")

    if not base_url:
        _print(i18n.t("missing_openai_config"), error=True)
        return 1

    import urllib.request
    import json

    url = base_url.rstrip("/") + "/models"
    
    # Auto-detect auth
    # 1. Bearer
    req = urllib.request.Request(url, method="GET")
    if api_key:
        req.add_header("Authorization", f"Bearer {api_key}")
    
    models_data = None
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                models_data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        # 2. x-api-key
        req = urllib.request.Request(url, method="GET")
        if api_key:
            req.add_header("x-api-key", api_key)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    models_data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            _print(i18n.t("models_error", err=e), error=True)
            return 1

    if models_data:
        data = models_data.get("data", [])
        if _RICH_AVAILABLE and _CONSOLE is not None:
            table = Table(title=i18n.t("doctor_models_title"), box=box.SIMPLE)
            table.add_column("ID", style="bold cyan")
            table.add_column("Owned By")
            for m in data:
                table.add_row(m.get("id"), m.get("owned_by", ""))
            _CONSOLE.print(table)
        else:
            _print(i18n.t("doctor_models_title") + ":")
            for m in data:
                _print(f"- {m.get('id')}")
    else:
        _print(i18n.t("doctor_no_models"), error=True)

    return 0


def _cmd_config_set(args: argparse.Namespace) -> int:
    updated = app_config.update_config(
        provider=args.provider,
        api_key=args.api_key,
        base_url=args.base_url,
        model=args.model,
        target_language=args.target_language,
        language=args.language,
    )

    _print(i18n.t("config_saved"), style="bold green" if _RICH_AVAILABLE else None)
    _print(i18n.t("config_provider", value=updated.get("provider", "")))
    _print(i18n.t("config_base_url", value=updated.get("base_url", "")))
    _print(i18n.t("config_model", value=updated.get("model", "")))
    _print(i18n.t("config_target_language", value=updated.get("target_language", "")))
    _print(i18n.t("config_language", value=updated.get("language", "")))
    _print(i18n.t("config_api_key", value=app_config.mask_secret(updated.get("api_key"))))
    return 0


def main() -> None:
    if len(sys.argv) == 1:
        sys.exit(_quick_translate())

    parser = argparse.ArgumentParser(
        prog="subtitle-translator",
        description=(
            "Subtitle Translator Toolkit\n\n"
            "Commands:\n"
            "  quick   One-click flow (pick -> split -> translate -> merge)\n"
            "  config  Show/set config\n"
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command")
    subparsers.required = True

    quick_parser = subparsers.add_parser(
        "quick",
        help="Pick an .srt and translate with saved config.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    quick_parser.add_argument(
        "--file",
        dest="file",
        help="Optional path to .srt. If omitted, opens a picker.",
    )
    quick_parser.add_argument(
        "--lines",
        dest="lines",
        type=int,
        default=2000,
        help="Approx lines per chunk (default: 2000).",
    )
    quick_parser.add_argument(
        "--output",
        dest="output",
        help="Optional output .srt path (default: <input>_translated.srt).",
    )
    quick_parser.add_argument(
        "--keep-temp",
        dest="keep_temp",
        action="store_true",
        help="Keep temp chunk folders for debugging.",
    )
    quick_parser.add_argument(
        "--reset",
        dest="reset",
        action="store_true",
        help="Delete existing work dir for this input and start fresh.",
    )
    quick_parser.set_defaults(func=_cmd_quick)

    config_parser = subparsers.add_parser(
        "config",
        help="Show or update config.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    config_sub = config_parser.add_subparsers(dest="config_command")
    config_sub.required = True

    config_show = config_sub.add_parser("show", help="Print current config.")
    config_show.set_defaults(func=_cmd_config_show)

    config_set = config_sub.add_parser("set", help="Save config.")
    config_set.add_argument(
        "--provider",
        choices=["gemini", "openai-compatible"],
        help="Default provider.",
    )
    config_set.add_argument("--api-key", help="Default API key.")
    config_set.add_argument("--base-url", help="OpenAI-compatible base URL.")
    config_set.add_argument("--model", help="Default model.")
    config_set.add_argument(
        "--target-language",
        dest="target_language",
        help="Default target language.",
    )
    config_set.add_argument(
        "--language",
        dest="language",
        choices=["en", "vi"],
        help="CLI UI language.",
    )
    config_set.set_defaults(func=_cmd_config_set)

    # doctor
    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Check configuration and connection.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    doctor_parser.set_defaults(func=_cmd_doctor)

    # models
    models_parser = subparsers.add_parser(
        "models",
        help="List available models from the configured endpoint.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    models_parser.set_defaults(func=_cmd_models)

    args = parser.parse_args()

    if hasattr(args, "func"):
        result = args.func(args)
        if isinstance(result, int):
            sys.exit(result)

    parser.print_help()
    sys.exit(1)


if __name__ == "__main__":
    _ensure_utf8_console()
    main()
