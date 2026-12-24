#!/usr/bin/env python3
"""Measures the writing speed of llama-swap models and writes the file the page shows under each model.

    egpu run gpu -- python3 page/perf_bench.py --url http://127.0.0.1:8080 --out perf.json main-model fast-model

Each result carries a fingerprint of the model's llama-swap entry, so the page can mark it outdated after a change."""
import argparse, hashlib, json, os, sys, time, urllib.request

CONFIG = os.environ.get("LLAMA_SWAP_CONFIG") or os.path.expanduser("~/.config/llama-swap/config.yaml")
PROMPTS = {"prose": "Describe a harbour at dawn in about 300 words.",
           "code": "Write a Python class for a LRU cache, with docstrings and tests."}


def empreinte(model, path=CONFIG):
    """Fingerprint of a model's llama-swap entry (needs PyYAML)."""
    import yaml
    with open(path, encoding="utf-8") as fh:
        config = yaml.safe_load(fh) or {}
    entry = json.dumps([config.get("macros", {}), config.get("models", {}).get(model)], sort_keys=True)
    return hashlib.sha256(entry.encode()).hexdigest()[:12]


def measure(url, model, tokens=256):
    out = {}
    for name, prompt in PROMPTS.items():
        body = json.dumps({"model": model, "max_tokens": tokens, "messages": [{"role": "user", "content": prompt}]})
        req = urllib.request.Request(url + "/v1/chat/completions", body.encode(), {"Content-Type": "application/json"})
        start = time.monotonic()
        with urllib.request.urlopen(req, timeout=900) as r:
            d = json.load(r)
        speed = (d.get("timings") or {}).get("predicted_per_second")
        out[name] = [round(speed or d["usage"]["completion_tokens"] / (time.monotonic() - start), 1)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="+")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--out", default="perf.json")
    a = ap.parse_args()
    try:
        with open(a.out, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {"models": {}}
    for model in a.models:
        data["models"][model] = {"writing": measure(a.url, model), "fingerprint": empreinte(model),
                                 "measured": time.strftime("%Y-%m-%d")}
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
