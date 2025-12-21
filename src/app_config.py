import json
import os
from typing import Any, Dict, Optional


CONFIG_FILE = "subtitle_translator_config.json"


def _config_path() -> str:
    return os.path.join(os.path.dirname(__file__), CONFIG_FILE)


def load_config() -> Dict[str, Any]:
    path = _config_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
        return {}
    except FileNotFoundError:
        print(f"DEBUG: Config file not found at {path}")
        return {}
    except Exception as e:
        print(f"DEBUG: Error loading config at {path}: {e}")
        return {}


def save_config(config: Dict[str, Any]) -> None:
    path = _config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
        f.write("\n")


def update_config(
    *,
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    target_language: Optional[str] = None,
    language: Optional[str] = None,
) -> Dict[str, Any]:
    current = load_config()

    if provider is not None:
        current["provider"] = provider
    if api_key is not None:
        current["api_key"] = api_key
    if base_url is not None:
        current["base_url"] = base_url
    if model is not None:
        current["model"] = model
    if target_language is not None:
        current["target_language"] = target_language
    if language is not None:
        current["language"] = language

    save_config(current)
    return current


def mask_secret(value: Optional[str], keep: int = 4) -> str:
    if not value:
        return ""
    value = str(value)
    if len(value) <= keep:
        return "*" * len(value)
    return value[:keep] + "..."
