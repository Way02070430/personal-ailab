#!/usr/bin/env python3
"""Smoke test local Qwen3.5-9B server for text, SSE streaming, and vision input."""
import base64
import datetime
import json
from pathlib import Path
import struct
import time
import urllib.request
import zlib

ROOT = Path(__file__).resolve().parent.parent


def load_server_config() -> tuple[dict, dict, str]:
    config = json.loads((ROOT / "configs/qwen3.5-9b.json").read_text(encoding="utf-8"))
    settings = config["server"]
    return config, settings, f"http://{settings['host']}:{settings['port']}"


def request_json(client, base_url: str, path: str, payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    req = urllib.request.Request(base_url + path, data=data, headers={"Content-Type": "application/json"})
    with client.open(req, timeout=180) as response:
        return json.load(response)


def run_completion(client, base_url: str, alias: str, messages: list[dict]) -> dict:
    started = time.perf_counter()
    result = request_json(
        client,
        base_url,
        "/v1/chat/completions",
        {"model": alias, "messages": messages, "max_tokens": 256, "stream": False},
    )
    elapsed = time.perf_counter() - started
    content = result["choices"][0]["message"].get("content", "")
    if not content.strip():
        raise RuntimeError("The model returned no answer text.")
    print(content, flush=True)
    return {"elapsed_seconds": elapsed, "response": result}


def run_stream_check(client, base_url: str, alias: str) -> dict:
    print("STREAM CHECK", flush=True)
    stream_prompt = "用不超过80个汉字说明Python列表和元组的区别。"
    payload = {
        "model": alias,
        "messages": [{"role": "user", "content": stream_prompt}],
        "max_tokens": 256,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    req = urllib.request.Request(base_url + "/v1/chat/completions", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    first_content = None
    chunks, events, done = [], [], False
    with client.open(req, timeout=180) as response:
        for raw in response:
            line = raw.decode().strip()
            if not line.startswith("data: "):
                continue
            if line == "data: [DONE]":
                done = True
                break
            event = json.loads(line[6:])
            events.append(event)
            for choice in event.get("choices", []):
                content = choice.get("delta", {}).get("content")
                if content:
                    if first_content is None:
                        first_content = time.perf_counter() - started
                    chunks.append(content)
    if not done or not chunks:
        raise RuntimeError("The streaming response was incomplete.")
    print("".join(chunks), flush=True)
    return {
        "prompt": stream_prompt,
        "first_content_seconds": first_content,
        "elapsed_seconds": time.perf_counter() - started,
        "content": "".join(chunks),
        "events": events,
    }


def png_chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def build_vision_png() -> bytes:
    width, height = 512, 256
    pixels = bytearray()
    for y in range(height):
        pixels.append(0)
        for x in range(width):
            if (x - 136) ** 2 + (y - 128) ** 2 <= 72 ** 2:
                pixels.extend((230, 30, 30))
            elif 304 <= x < 448 and 56 <= y < 200:
                pixels.extend((30, 60, 230))
            else:
                pixels.extend((255, 255, 255))
    png = b"\x89PNG\r\n\x1a\n"
    png += png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    return png + png_chunk(b"IDAT", zlib.compress(pixels)) + png_chunk(b"IEND", b"")


def main() -> None:
    config, settings, base_url = load_server_config()
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    health = request_json(client, base_url, "/health")
    models = request_json(client, base_url, "/v1/models")
    if settings["alias"] not in [item["id"] for item in models["data"]]:
        raise RuntimeError("The expected model is not loaded.")
    report = {
        "verified_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model_config": config,
        "base_url": base_url,
        "health": health,
        "models": models,
        "scope": "Single-request functional smoke checks; not a full quality or throughput benchmark.",
    }
    print("TEXT CHECK", flush=True)
    text_prompt = "请用中文简要解释KV cache，并计算17乘23。答案必须包含计算结果。"
    report["text"] = {"prompt": text_prompt, **run_completion(client, base_url, settings["alias"], [{"role": "user", "content": text_prompt}])}
    if "391" not in report["text"]["response"]["choices"][0]["message"]["content"]:
        raise RuntimeError("The arithmetic answer did not contain 391.")
    report["stream"] = run_stream_check(client, base_url, settings["alias"])
    print("VISION CHECK", flush=True)
    png = build_vision_png()
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "vision-smoke-input.png").write_bytes(png)
    vision_prompt = "用一句中文描述左右两个图形的颜色和形状。"
    message = {
        "role": "user",
        "content": [
            {"type": "text", "text": vision_prompt},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode()}},
        ],
    }
    report["vision"] = {"prompt": vision_prompt, "expected": "Left: red circle. Right: blue square.", **run_completion(client, base_url, settings["alias"], [message])}
    vision_answer = report["vision"]["response"]["choices"][0]["message"]["content"]
    if not all(word in vision_answer for word in ["红", "蓝", "圆"]):
        raise RuntimeError("The image answer did not identify the expected colors and circle.")
    (reports / "qwen3.5-9b-smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PASS: text, SSE streaming, and image input. Report:", reports / "qwen3.5-9b-smoke.json", flush=True)


if __name__ == "__main__":
    main()
