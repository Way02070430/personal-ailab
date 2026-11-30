#!/usr/bin/env python3
"""Bounded local-engine benchmark; no cloud API or conversation writes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import time

import httpx

ROOT = Path(__file__).resolve().parent.parent


def summary(values):
    return {"median": statistics.median(values), "min": min(values), "max": max(values)}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--output-tokens", type=int, default=128)
    parser.add_argument("--prompt-tokens", type=int, nargs="+", default=[256, 2048, 8192])
    parser.add_argument("--report", type=Path, default=ROOT / "reports/inference-baseline.json")
    parser.add_argument(
        "--prefix-reuse-only",
        action="store_true",
        help="Compare a fresh 2048-token prompt with an identical cached prompt",
    )
    args = parser.parse_args(argv)
    if not (1 <= args.repeats <= 10 and 16 <= args.output_tokens <= 512):
        parser.error("Use 1..10 repeats and 16..512 output tokens.")
    if not args.prompt_tokens or not all(32 <= n <= 16000 for n in args.prompt_tokens):
        parser.error("Prompt sizes must be 32..16000.")
    return args


def build_initial_report(args) -> dict:
    config = json.loads((ROOT / "configs/qwen3.5-9b.json").read_text(encoding="utf-8"))
    gpu = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu,power.draw",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
    )
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "engine_lock": json.loads((ROOT / "configs/llama-cpp.lock.json").read_text(encoding="utf-8")),
        "model_sha256": config["files"][0]["sha256"],
        "method": {
            "endpoint": "127.0.0.1:8080/completion",
            "cache_prompt": False,
            "ignore_eos": True,
            "temperature": 0,
            "seed": 42,
            "output_tokens": args.output_tokens,
            "repeats": args.repeats,
            "warmup_excluded": True,
            "concurrency": 1,
            "quality_evaluation": False,
        },
        "health_rtt_ms": {},
        "runs": [],
        "summary": [],
        "paid_cloud_requests": 0,
        "gpu_before": gpu.stdout.strip() if gpu.returncode == 0 else "unavailable",
    }


def probe_health_rtt(client: httpx.Client) -> dict:
    results = {}
    for base in ("http://127.0.0.1:8080", "http://127.0.0.1:8010", "http://127.0.0.1:8012"):
        path = "/health" if base.endswith(":8080") else "/api/health"
        timings = []
        try:
            # Exclude connection setup; this is health RTT, not generation overhead.
            client.get(base + path).raise_for_status()
            for _ in range(10):
                started = time.perf_counter()
                client.get(base + path).raise_for_status()
                timings.append((time.perf_counter() - started) * 1000)
            results[base] = summary(timings)
        except httpx.HTTPError as error:
            results[base] = {"error": type(error).__name__}
    return results


def prepare_engine_fixture(client: httpx.Client, report: dict) -> list[int]:
    props = client.get("http://127.0.0.1:8080/props")
    props.raise_for_status()
    report["engine_settings"] = {
        key: props.json().get(key) for key in ("total_slots", "default_generation_settings", "modalities")
    }
    slots = client.get("http://127.0.0.1:8080/slots")
    if slots.is_success and any(slot.get("is_processing") for slot in slots.json()):
        raise SystemExit("Model is serving another request; retry when idle.")
    fixture = "\n".join(
        f"Record {i:05d}: value {(i * 7919) % 100003}; explain memory access and matrix computation."
        for i in range(2000)
    )
    tokenized = client.post("http://127.0.0.1:8080/tokenize", json={"content": fixture, "add_special": True})
    tokenized.raise_for_status()
    report["fixture_sha256"] = hashlib.sha256(fixture.encode()).hexdigest()
    return tokenized.json()["tokens"]


def run_completion(client: httpx.Client, prompt: list[int], output: int, cache: bool = False) -> dict:
    body = {
        "prompt": prompt,
        "n_predict": output,
        "stream": True,
        "cache_prompt": cache,
        "ignore_eos": True,
        "temperature": 0,
        "seed": 42,
    }
    start = time.perf_counter()
    first_ms = None
    final = None
    with client.stream("POST", "http://127.0.0.1:8080/completion", json=body) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            event = json.loads(line[5:])
            if "error" in event:
                raise RuntimeError("Engine returned a stream error")
            if event.get("content") and first_ms is None:
                first_ms = (time.perf_counter() - start) * 1000
            if event.get("stop"):
                final = event
    if not final or first_ms is None:
        raise RuntimeError("Missing completion timing or first content")
    timings = final["timings"]
    if timings["predicted_n"] != output:
        raise RuntimeError("Output token budget was not reached")
    return {
        "first_content_ms": first_ms,
        "wall_ms": (time.perf_counter() - start) * 1000,
        "timings": timings,
        "tokens_cached": final.get("tokens_cached"),
    }


def write_report(report_path: Path, report: dict) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def run_prefix_experiment(client: httpx.Client, tokens: list[int], args, report: dict) -> None:
    report["method"]["experiment"] = "paired cold / repeated identical 2048-token prefix"
    report["method"]["cache_prompt"] = "false then true in each pair"
    for repeat in range(args.repeats):
        cold = run_completion(client, tokens[:2048], args.output_tokens, cache=False)
        warm = run_completion(client, tokens[:2048], args.output_tokens, cache=True)
        report["runs"].append({"repeat": repeat + 1, "cold": cold, "warm": warm})
        print(
            json.dumps(
                {
                    "repeat": repeat + 1,
                    "cold_first_content_ms": cold["first_content_ms"],
                    "warm_first_content_ms": warm["first_content_ms"],
                    "warm_cache_n": warm["timings"].get("cache_n"),
                }
            ),
            flush=True,
        )
    report["complete"] = True
    write_report(args.report, report)


def run_prompt_sweep(client: httpx.Client, tokens: list[int], args, report: dict) -> None:
    for size in args.prompt_tokens:
        if len(tokens) < size:
            raise RuntimeError("Fixture too short")
        group = []
        for repeat in range(args.repeats):
            result = {"requested_prompt_tokens": size, "repeat": repeat + 1, **run_completion(client, tokens[:size], args.output_tokens)}
            group.append(result)
            report["runs"].append(result)
            write_report(args.report, report)
            print(
                json.dumps(
                    {
                        "prompt_tokens": size,
                        "repeat": repeat + 1,
                        "ttft_ms": round(result["first_content_ms"], 2),
                        "prefill_tps": round(result["timings"]["prompt_per_second"], 2),
                        "decode_tps": round(result["timings"]["predicted_per_second"], 2),
                    }
                ),
                flush=True,
            )
        report["summary"].append(
            {
                "prompt_tokens": size,
                "first_content_ms": summary([x["first_content_ms"] for x in group]),
                "prefill_tps": summary([x["timings"]["prompt_per_second"] for x in group]),
                "decode_tps": summary([x["timings"]["predicted_per_second"] for x in group]),
                "prompt_ms": summary([x["timings"]["prompt_ms"] for x in group]),
                "decode_ms": summary([x["timings"]["predicted_ms"] for x in group]),
            }
        )
    report["complete"] = True
    write_report(args.report, report)
    print(f"Report: {args.report}")


def main(argv=None) -> None:
    args = parse_args(argv)
    report = build_initial_report(args)
    with httpx.Client(trust_env=False, timeout=httpx.Timeout(180, connect=5)) as client:
        report["health_rtt_ms"] = probe_health_rtt(client)
        tokens = prepare_engine_fixture(client, report)
        run_completion(client, tokens[:64], 16)
        if args.prefix_reuse_only:
            run_prefix_experiment(client, tokens, args, report)
            return
        run_prompt_sweep(client, tokens, args, report)


if __name__ == "__main__":
    main()
