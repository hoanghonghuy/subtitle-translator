"""Gemini SRT Translator module.

This module implements subtitle translation using Google's Gemini API (REST).
It follows the same structure and configuration pattern as `openai_compatible_srt_translator.py`
to ensure compatibility with `translate_app.py`.

Config globals (set by translate_app.py):
- gemini_api_key: str | None
- model: str
- input_file: str
- output_file: str | None
- target_language: str
- description: str | None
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
from typing import Dict, Iterable, List, Optional, Tuple, Any

try:
    import pysrt
except Exception as exc:  # pragma: no cover
    raise RuntimeError("Thiếu thư viện 'pysrt'. Hãy cài đặt: pip install pysrt") from exc


# ---- Globals configured by translate_app.py ----
gemini_api_key: Optional[str] = None
model: str = "gemini-1.5-flash"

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


def _call_gemini_api(
    *,
    api_key_value: str,
    model_value: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.3,
    max_tokens: int = 8192, # Gemini supports large output
    retries: int = 4,
) -> str:
    # Construct URL for Gemini API
    # Using v1beta to ensure broad model support including 1.5
    # Pattern: https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}
    
    # Clean model name if needed (sometimes people pass models/gemini-pro)
    model_name = model_value
    if not model_name.startswith("models/") and "/" not in model_name:
        # Default assumption if just "gemini-pro" or "gemini-1.5-flash"
        # However, the URL format puts "models/" implicitly if using the resource path, 
        # but the standard REST endpoint usually takes just the model ID in the path.
        pass
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key_value}"

    headers = {
        "Content-Type": "application/json",
    }

    # Gemini REST API structure
    # We combine system prompt and user prompt because system_instruction is available but 
    # putting it in contents is often more robust for simple REST calls across versions.
    # However, let's try to use the chat structure if possible.
    # For simplicity and robustness: Combined prompt works very well with Gemini.
    
    combined_prompt = f"{system_prompt}\n\n{user_prompt}"

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": combined_prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
        "safetySettings": [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE"
            }
        ]
    }

    last_error: Optional[Exception] = None
    for attempt in range(retries):
        try:
            data = _http_post_json(url, headers, payload)
            
            # Parse Gemini Response
            # { "candidates": [ { "content": { "parts": [ { "text": "..." } ] } } ] }
            candidates = data.get("candidates", [])
            if not candidates:
                # Check for promptFeedback block if blocked
                feedback = data.get("promptFeedback", {})
                if feedback:
                    raise RuntimeError(f"Gemini blocked content: {feedback}")
                raise RuntimeError("Gemini returned no candidates.")
                
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                 return ""
                 
            return parts[0].get("text", "")

        except urllib.error.HTTPError as e:
            body = None
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                body = None

            retriable = e.code in {408, 409, 429, 500, 502, 503, 504}
            last_error = RuntimeError(
                f"HTTP {e.code} calling Gemini API. Body: {body}"
            )
            if not retriable or attempt == retries - 1:
                raise last_error
            time.sleep(2 * (2**attempt)) # Aggressive backoff for Gemini
            
        except Exception as e:
            last_error = e
            if attempt == retries - 1:
                raise
            time.sleep(2 * (2**attempt))

    raise last_error or RuntimeError("Failed to call Gemini API")


def _build_prompts(
    *,
    target_lang: str,
    context: Optional[str],
    context_before: Optional[List[str]] = None,
    context_after: Optional[List[str]] = None
) -> Tuple[str, str]:
    # Similar to OpenAI translator but optimized slightly for Gemini's preference for clear instructions
    sys_lines = [
        "You are a professional subtitle translator.",
        "STRICT RULES:",
        "1. Keep ALL '[[[SEGMENT n]]]' markers exactly as they are. Do NOT merge or split segments.",
        "2. Do NOT add any preamble, titles, or explanations. Just the translated segments.",
        "3. Translate naturally and fluently like a native speaker.",
        "4. You MUST preserve the timing structure, so every input segment must have exactly one corresponding output segment.",
        "5. Capitalize the first letter of sentences and use proper punctuation (periods, question marks, etc.).",
        "6. If a segment is too long, use line breaks (newlines) within the segment to improve readability.",
    ]
    if context:
        sys_lines.append(f"Context/Description: {context.strip()}")

    system_prompt = "\n".join(sys_lines)

    user_prompt_parts = []
    
    if context_before:
        user_prompt_parts.append("--- PREVIOUS CONTEXT (Do not translate this - just for reference) ---")
        user_prompt_parts.extend(context_before)
        user_prompt_parts.append("--- END PREVIOUS CONTEXT ---\n")

    user_prompt_parts.append(f"Translate the following subtitle segments to {target_lang}.")
    
    if context_after:
        user_prompt_parts.append("\n--- UPCOMING CONTEXT (Do not translate this - just for reference) ---")
        user_prompt_parts.extend(context_after)
        user_prompt_parts.append("--- END UPCOMING CONTEXT ---\n")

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
        raise RuntimeError("No [[[SEGMENT n]]] markers found in model output.")

    out: Dict[int, str] = {}
    for i, m in enumerate(matches):
        idx = int(m.group(1))
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(translated)
        chunk = translated[start:end].strip("\n")
        out[idx] = chunk.strip()
    return out


def _iter_segment_batches(segments: List[_Segment], max_chars: int = 12000) -> Iterable[Tuple[List[_Segment], List[str], List[str]]]:
    # Gemini has a large context window, we can use larger batches
    # But for safety and progress saving, we still chunk it.
    batch: List[_Segment] = []
    current_len = 0
    
    context_window = 10 # Increased context window for better quality
    
    for i, seg in enumerate(segments):
        seg_len = len(seg.text) + 32
        if batch and current_len + seg_len > max_chars:
            start_idx = segments.index(batch[0])
            end_idx = segments.index(batch[-1])
            
            # Context BEFORE: segments preceding the batch
            ctx_before = [s.text for s in segments[max(0, start_idx - context_window):start_idx]]
            
            # Context AFTER: segments following the batch (Future context!)
            # We peek ahead `context_window` segments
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
        raise RuntimeError("Input file not set (input_file)")
    if not target_language:
        raise RuntimeError("Target language not set (target_language)")

    # Retrieve global config set by translate_app
    api_key_value = (gemini_api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key_value:
        raise RuntimeError(
            "Missing Gemini API key. Pass --api-key or set GEMINI_API_KEY env var."
        )

    model_value = (model or "gemini-1.5-flash").strip()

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
                translated_by_idx = {int(k): v for k, v in ckpt_data.get("segments", {}).items()}
            print(f"Resumed from checkpoint: {len(translated_by_idx)} segments loaded.")
        except Exception as e:
            print(f"Warning: Failed to load checkpoint: {e}", file=sys.stderr)

    # 2. Process batches
    total_segments = len(segments)
    
    # Larger batch size for Gemini
    for batch, ctx_before, ctx_after in _iter_segment_batches(segments, max_chars=12000):
        if all(seg.idx in translated_by_idx for seg in batch):
            continue

        packed = _pack_segments(batch)
        
        system_prompt, user_prompt_prefix = _build_prompts(
            target_lang=target_language,
            context=description,
            context_before=ctx_before,
            context_after=ctx_after
        )
        
        user_prompt = user_prompt_prefix + "\n" + packed

        try:
            content = _call_gemini_api(
                api_key_value=api_key_value,
                model_value=model_value,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )

            try:
                mapping = _unpack_segments(content)
            except Exception as parse_err:
                print(f"Warning: Parse error (start_idx={batch[0].idx}). Retrying with repair...", file=sys.stderr)
                repair_prompt = (
                    f"The previous output had a format error: {parse_err}\n"
                    "Please re-generate the translation using EXACTLY this format:\n"
                    "[[[SEGMENT <id>]]]\n<translated_text>\n\n"
                    "Input:\n" + packed
                )
                content_repaired = _call_gemini_api(
                    api_key_value=api_key_value,
                    model_value=model_value,
                    system_prompt=system_prompt,
                    user_prompt=repair_prompt,
                )
                mapping = _unpack_segments(content_repaired)

            translated_by_idx.update(mapping)

            # 3. Save checkpoint
            with open(checkpoint_path, "w", encoding="utf-8") as f:
                json.dump({"segments": translated_by_idx}, f, ensure_ascii=False)

            # Rate limit - Gemini Free tier has limits, but Flash is high. 
            # 1 second sleep is safe.
            time.sleep(1.0)

        except Exception as e:
            print(f"Error translating batch (start_idx={batch[0].idx}): {e}", file=sys.stderr)
            raise e

    # 4. Final save
    for idx, item in enumerate(subs):
        if idx in translated_by_idx:
            item.text = translated_by_idx[idx]

    subs.save(out_path, encoding="utf-8")

    # 5. Cleanup
    if os.path.exists(checkpoint_path):
        os.remove(checkpoint_path)
