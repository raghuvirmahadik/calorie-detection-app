"""Photo -> list of foods. The model only IDENTIFIES foods and portions.
Calories always come from our own database (calc.py), never from the model.

Providers (set VISION_PROVIDER in .env):
  demo       (default) no API key needed. Returns a canned meal so you can test the whole flow. It does NOT look at the photo.
  gemini     sends the photo to Google's Gemini API (has a free tier). Needs GEMINI_API_KEY in .env.
  anthropic  sends the photo to a Claude vision model (pay per use). Needs ANTHROPIC_API_KEY in .env.
"""
import base64
import hashlib
import json
import os
import re
import time

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

load_dotenv()  # reads .env into environment variables (the key never appears in code)

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_BYTES = 5 * 1024 * 1024
API_URL = "https://api.anthropic.com/v1/messages"
MAX_FOODS = 15
RETRY_CODES = {429, 500, 502, 503, 504}   # temporary problems worth retrying


class VisionError(Exception):
    """Raised for any problem in the photo step, with a message that is safe to show the user."""


class DetectedFood(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    quantity: float = Field(default=1, gt=0, le=20)
    grams: float | None = Field(default=None, gt=0, le=2000)


PROMPT = """You are the food-recognition step of a calorie app.
Look at the meal photo and list every distinct food or drink you can see.
Rules:
- Use simple common names. Prefer these known names when they fit: {names}
- quantity = number of standard servings or pieces (2 for two rotis, 0.5 for half a bowl).
- Add grams only if you can reasonably judge the weight; otherwise leave it out.
- Do NOT guess calories. Do NOT list foods you cannot see.
- Reply with ONLY a JSON array and no other text.
  Example: [{{"name": "roti", "quantity": 2}}, {{"name": "dal", "quantity": 1}}]
- If the image contains no food, reply with []"""

DEMO_MEALS = [
    [{"name": "roti", "quantity": 2}, {"name": "dal", "quantity": 1}, {"name": "rice", "quantity": 1}],
    [{"name": "idli", "quantity": 3}, {"name": "sambar", "quantity": 1}],
    [{"name": "egg", "quantity": 2}, {"name": "bread", "quantity": 2}],
]


def provider():
    return os.getenv("VISION_PROVIDER", "demo").strip().lower()


def sniff_image_type(data):
    """Check the file's first bytes. The browser-supplied content type can be faked; the bytes can't."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def parse_model_json(text):
    """Model output is untrusted text. Extract the JSON array and validate every field."""
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end < start:
        raise VisionError("The vision model did not return a food list. Please try another photo.")
    try:
        raw = json.loads(text[start:end + 1])
        if not isinstance(raw, list):
            raise ValueError
        return [DetectedFood(**r) for r in raw[:MAX_FOODS]]
    except (ValueError, TypeError, ValidationError):
        raise VisionError("The vision model returned an unreadable food list. Please try again.") from None


def _post_with_retry(url, headers, body, timeout, attempts=3):
    """Cloud APIs sometimes answer 503 ("busy") for a moment. Retry a couple of times with a short pause."""
    for attempt in range(1, attempts + 1):
        try:
            r = httpx.post(url, headers=headers, json=body, timeout=timeout)
            r.raise_for_status()
            return r
        except httpx.HTTPStatusError as e:
            if e.response.status_code in RETRY_CODES and attempt < attempts:
                time.sleep(2 * attempt)
                continue
            raise
        except httpx.TransportError:
            if attempt < attempts:
                time.sleep(2 * attempt)
                continue
            raise


def _demo(image_bytes):
    pick = int(hashlib.sha256(image_bytes).hexdigest(), 16) % len(DEMO_MEALS)
    return [DetectedFood(**d) for d in DEMO_MEALS[pick]]


def _call_anthropic(image_bytes, media_type, known_names):
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        raise VisionError("ANTHROPIC_API_KEY is not set. Add it to your .env file (see .env.example).")
    body = {
        "model": os.getenv("VISION_MODEL", "claude-sonnet-5-5"),
        "max_tokens": 600,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                             "data": base64.b64encode(image_bytes).decode()}},
                {"type": "text", "text": PROMPT.format(names=", ".join(known_names))},
            ],
        }],
    }
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    try:
        r = _post_with_retry(API_URL, headers, body, 30)
    except httpx.HTTPStatusError as e:
        raise VisionError(_status_message(e.response.status_code)) from None
    except httpx.HTTPError:
        raise VisionError("Could not reach the vision service.") from None
    text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    return parse_model_json(text)


def _status_message(code):
    if code == 429:
        return "Rate limit reached (status 429). Wait a minute and try again."
    if code == 503:
        return "The vision service is busy right now (status 503). Try again in a moment."
    if code in (401, 403):
        return f"The vision service rejected the API key (status {code}). Check the key in your .env file."
    return f"The vision service returned an error (status {code})."


def _call_gemini(image_bytes, media_type, known_names):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise VisionError("GEMINI_API_KEY is not set. Add it to your .env file (see .env.example).")
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise VisionError("GEMINI_MODEL contains invalid characters.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [
            {"inline_data": {"mime_type": media_type, "data": base64.b64encode(image_bytes).decode()}},
            {"text": PROMPT.format(names=", ".join(known_names))},
        ]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 2048},
    }
    # The key travels in a header, never in the URL, so it does not end up in logs or browser history.
    headers = {"x-goog-api-key": key, "content-type": "application/json"}
    try:
        r = _post_with_retry(url, headers, body, 45)
    except httpx.HTTPStatusError as e:
        raise VisionError(_status_message(e.response.status_code)) from None
    except httpx.HTTPError:
        raise VisionError("Could not reach the vision service.") from None
    try:
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError, ValueError):
        raise VisionError("The vision service returned no answer for this photo.") from None
    return parse_model_json(text)


def identify_foods(image_bytes, media_type, known_names):
    mode = provider()
    if mode == "demo":
        return _demo(image_bytes)
    if mode == "gemini":
        return _call_gemini(image_bytes, media_type, known_names)
    if mode == "anthropic":
        return _call_anthropic(image_bytes, media_type, known_names)
    raise VisionError(f"Unknown VISION_PROVIDER '{mode}'. Use 'demo', 'gemini' or 'anthropic'.")
