"""OpenAI-compatible SRT translator.

- Uses the OpenAI-compatible Chat Completions endpoint: POST {base_url}/v1/chat/completions
- Avoids a hard dependency on the official OpenAI SDK by using urllib.

This module follows the same global-variable configuration style as the missing
`gemini_srt_translator` module referenced by `translate_app.py`.

Config globals (set by translate_app.py):
- api_key: str | None
- base_url: str
- model: str
- input_file: str
- output_file: str | None
- target_language: str
- description: str | None

Call `translate()` to perform translation.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple


try:
    import pysrt
except Exception as exc:  # pragma: no cover
    raise RuntimeError("Thiếu thư viện 'pysrt'. Hãy cài đặt: pip install pysrt") from exc


# ---- Globals configured by translate_app.py ----
api_key: Optional[str] = None
base_url: str = "https://api.openai.com"
model: str = "gpt-4o-mini"

input_file: Optional[str] = None
output_file: Optional[str] = None

# Language name like: Vietnamese, English, Japanese, ...
target_language: Optional[str] = None

# Optional extra context.
description: Optional[str] = None


@dataclass(frozen=True)
class _Segment:
    idx: int
    text: str


_SEGMENT_RE = re.compile(r"\[\[\[SEGMENT\s+(\d+)\]\]\]")


def _normalize_base_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return "https://api.openai.com/v1"

    url = url.rstrip("/")
    if url.endswith("/v1"):
        return url
    return url + "/v1"


def _chat_completions_url(url: str) -> str:
    return _normalize_base_url(url) + "/chat/completions"


def _strip_code_fences(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```\s*$", "", text)
    return text.strip()


def _http_post_json(url: str, headers: Dict[str, str], payload: dict, timeout_s: int = 180) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    for k, v in headers.items():
        req.add_header(k, v)

    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def _call_openai_compatible_chat(
    *,
    api_key_value: str,
    base_url_value: str,
    model_value: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_tokens: int = 4096,
    retries: int = 4,
) -> str:
    url = _chat_completions_url(base_url_value)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key_value}",
    }

    payload = {
        "model": model_value,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    last_error: Optional[Exception] = None
    for attempt in range(retries):
        try:
            data = _http_post_json(url, headers, payload)
            return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            body = None
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                body = None

            retriable = e.code in {408, 409, 425, 429, 500, 502, 503, 504}
            last_error = RuntimeError(
                f"HTTP {e.code} khi gọi OpenAI-compatible endpoint '{url}'. Body: {body}"
            )
            if not retriable or attempt == retries - 1:
                raise last_error
            time.sleep(1.5 * (2**attempt))
        except Exception as e:
            last_error = e
            if attempt == retries - 1:
                raise
            time.sleep(1.5 * (2**attempt))

    raise last_error or RuntimeError("Không gọi được OpenAI-compatible API")


def _build_prompts(
    *,
    target_lang: str,
    context: Optional[str],
    context_before: Optional[List[str]] = None,
    context_after: Optional[List[str]] = None
) -> Tuple[str, str]:
    sys_lines = [
        "You are a professional subtitle translator.",
        "STRICT RULES:",
        "1. Keep ALL '[[[SEGMENT n]]]' markers exactly as they are. Do NOT merge or split segments.",
        "2. Do NOT add any preamble, titles, or explanations. Just the translated segments.",
        "3. Translate naturally and fluently, using appropriate idiom and tone.",
        "4. Capitalize the first letter of sentences and use proper punctuation (periods, question marks, etc.).",
        "5. If a segment is too long, use line breaks (newlines) within the segment to improve readability.",
    ]
    if context:
        sys_lines.append("Additional context:")
        sys_lines.append(context.strip())

    system_prompt = "\n".join(sys_lines)

    user_prompt_parts = []
    
    if context_before:
        user_prompt_parts.append("--- PREVIOUS CONTEXT (Do not translate this) ---")
        user_prompt_parts.extend(context_before)
        user_prompt_parts.append("-----------------------------------------")

    user_prompt_parts.append(f"Translate the following content to: {target_lang}.")
    
    if context_after:
        user_prompt_parts.append("\n--- UPCOMING CONTEXT (Do not translate this) ---")
        user_prompt_parts.extend(context_after)
        user_prompt_parts.append("-----------------------------------------")

    user_prompt_parts.append("Format: [[[SEGMENT <id>]]]\n<Translated Text>\n")

    user_prompt_prefix = "\n".join(user_prompt_parts)

    return system_prompt, user_prompt_prefix


def _pack_segments(segments: List[_Segment]) -> str:
    parts: List[str] = []
    for seg in segments:
        parts.append(f"[[[SEGMENT {seg.idx}]]]")
        parts.append(seg.text)
        parts.append("")
    return "\n".join(parts).strip() + "\n"


def _unpack_segments(translated: str) -> Dict[int, str]:
    translated = _strip_code_fences(translated)

    matches = list(_SEGMENT_RE.finditer(translated))
    if not matches:
        raise RuntimeError("Không tìm thấy marker [[[SEGMENT n]]] trong phản hồi model.")

    out: Dict[int, str] = {}
    for i, m in enumerate(matches):
        idx = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(translated)
        chunk = translated[start:end].strip("\n")
        out[idx] = chunk.strip()
    return out


def _iter_segment_batches(segments: List[_Segment], max_chars: int = 8000) -> Iterable[Tuple[List[_Segment], List[str], List[str]]]:
    batch: List[_Segment] = []
    current_len = 0
    
    context_window = 5 # Number of segments for context
    
    for i, seg in enumerate(segments):
        seg_len = len(seg.text) + 32
        if batch and current_len + seg_len > max_chars:
            start_idx = segments.index(batch[0])
            end_idx = segments.index(batch[-1])
            
            # Context before
            ctx_before = [s.text for s in segments[max(0, start_idx - context_window):start_idx]]
            
            # Context after (Future)
            ctx_after = [s.text for s in segments[end_idx + 1 : min(len(segments), end_idx + 1 + context_window)]]

            yield batch, ctx_before, ctx_after
            
            batch = []
            current_len = 0
            
        batch.append(seg)
        current_len += seg_len

    if batch:
        start_idx = segments.index(batch[0])
        ctx_before = [s.text for s in segments[max(0, start_idx - context_window):start_idx]]
        yield batch, ctx_before, []


def _default_output_path(input_path: str) -> str:
    root, ext = os.path.splitext(input_path)
    return f"{root}_translated{ext or '.srt'}"


def translate() -> None:
    if not input_file:
        raise RuntimeError("Chưa thiết lập input_file")
    if not target_language:
        raise RuntimeError("Chưa thiết lập target_language")

    api_key_value = (api_key or os.environ.get("OPENAI_API_KEY") or "").strip()
    if not api_key_value:
        raise RuntimeError(
            "Thiếu API key. Hãy truyền --api-key hoặc đặt biến môi trường OPENAI_API_KEY"
        )

    base_url_value = _normalize_base_url(base_url or os.environ.get("OPENAI_BASE_URL") or "")
    model_value = (model or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini").strip()

    in_path = input_file
    out_path = output_file or _default_output_path(in_path)

    subs = pysrt.open(in_path, encoding="utf-8-sig")

    segments: List[_Segment] = []
    for idx, item in enumerate(subs):
        segments.append(_Segment(idx=idx, text=item.text or ""))

    translated_by_idx: Dict[int, str] = {}
    checkpoint_path = out_path + ".ckpt.json"

    # 1. Load checkpoint if exists
    if os.path.exists(checkpoint_path):
        try:
            with open(checkpoint_path, "r", encoding="utf-8") as f:
                ckpt_data = json.load(f)
                # JSON keys are always strings, convert back to int
                translated_by_idx = {int(k): v for k, v in ckpt_data.get("segments", {}).items()}
            print(f"Resumed from checkpoint: {len(translated_by_idx)} segments loaded.")
        except Exception as e:
            print(f"Warning: Failed to load checkpoint: {e}", file=sys.stderr)

    # 2. Process batches
    total_segments = len(segments)
    
    for batch, ctx_before, ctx_after in _iter_segment_batches(segments):
        # Check if this batch is already fully translated
        if all(seg.idx in translated_by_idx for seg in batch):
            continue

        packed = _pack_segments(batch)
        
        # Re-build system prompt/user prompt with specific context for this batch
        system_prompt, user_prompt_prefix = _build_prompts(
            target_lang=target_language,
            context=description,
            context_before=ctx_before,
            context_after=ctx_after
        )
        
        user_prompt = user_prompt_prefix + packed

        try:
            content = _call_openai_compatible_chat(
                api_key_value=api_key_value,
                base_url_value=base_url_value,
                model_value=model_value,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )

            try:
                mapping = _unpack_segments(content)
            except Exception as parse_err:
                print(f"Warning: Failed to parse output (start_idx={batch[0].idx}). Retrying with repair prompt...", file=sys.stderr)
                # Attempt repair
                repair_prompt = (
                    f"The previous output had a format error: {parse_err}\n"
                    "Please re-generate the translation for these segments using EXACTLY the format:\n"
                    "[[[SEGMENT <id>]]]\n"
                    "<translated_text>\n\n"
                    "Original input:\n" + packed
                )
                content_repaired = _call_openai_compatible_chat(
                    api_key_value=api_key_value,
                    base_url_value=base_url_value,
                    model_value=model_value,
                    system_prompt=system_prompt,
                    user_prompt=repair_prompt,
                )
                mapping = _unpack_segments(content_repaired)

            translated_by_idx.update(mapping)

            # 3. Save checkpoint after each successful batch
            with open(checkpoint_path, "w", encoding="utf-8") as f:
                # Convert int keys to string for JSON dumping (though json.dump does it automatically, it's safer to be explicit or just let it handle it)
                json.dump({"segments": translated_by_idx}, f, ensure_ascii=False)

            # Rate limit
            time.sleep(0.2)

        except Exception as e:
            print(f"Error translating batch (start_idx={batch[0].idx}): {e}", file=sys.stderr)
            # Fallback: translate segment by segment (safe mode) - TO BE IMPLEMENTED IF NEEDED
            # For now, just re-raise to trigger chunk retry from CLI
            raise e

    # 4. Final save
    for idx, item in enumerate(subs):
        if idx in translated_by_idx:
            item.text = translated_by_idx[idx]

    subs.save(out_path, encoding="utf-8")

    # 5. Cleanup checkpoint
    if os.path.exists(checkpoint_path):
        os.remove(checkpoint_path)
