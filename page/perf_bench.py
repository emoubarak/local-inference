#!/usr/bin/env python3
"""Measures llama-swap models and writes the file the page shows: writing and reading speed, an agent session,
two-digit multiplications, parallel-chat throughput (the same short generation at 1/2/4 concurrent chats,
capped by the model's -np), load time and peak VRAM.

    egpu usage -- python3 page/perf_bench.py --out perf.json main-model fast-model
    python3 page/perf_bench.py --out perf.json --check main-model      # exit 1 if a model changed since measured
    egpu usage -- python3 page/perf_bench.py --out perf.json --if-changed main-model fast-model

Run it under `egpu usage`, not `egpu run gpu`: a gpu reservation forbids llama-swap to load the model. Each result
carries a fingerprint of the model's llama-swap entry and of the files it names, so the page can mark it outdated."""
import argparse, concurrent.futures, hashlib, json, os, random, re, subprocess, sys, threading, time, urllib.request

CONFIG = os.environ.get("LLAMA_SWAP_CONFIG") or os.path.expanduser("~/.config/llama-swap/config.yaml")
NVSMI = os.environ.get("EGPU_NVSMI", "nvidia-smi")
WRITING = [("prose", "Write a 20 line poem about the sea in winter.", 600),
           ("code", "Write a Python LRUCache class (get, put, capacity) with its pytest tests.", 800),
           ("tri", 'Classify this comment and propose a short reply. Answer in JSON {"category": '
                   '"question|compliment|spam", "text": "..."}.\n\nComment: "Great video, which game is that?"', 200)]


def empreinte(model, path=CONFIG):
    """Fingerprint of a model's llama-swap entry and of the files its command names (needs PyYAML)."""
    import yaml
    with open(path, encoding="utf-8") as fh:
        config = yaml.safe_load(fh) or {}
    macros, entry = config.get("macros") or {}, (config.get("models") or {}).get(model) or {}
    h = hashlib.sha256(json.dumps([macros, entry], sort_keys=True).encode())
    command = str(entry.get("cmd", ""))
    for name, value in macros.items():
        command = command.replace("${" + name + "}", str(value))
    for word in sorted(set(re.split(r"[\s\"';]+", command))):
        if os.path.isabs(word) and os.path.isfile(word) and not word.endswith(".log"):
            st = os.stat(word)
            h.update(f"{word}:{st.st_size}:{int(st.st_mtime)}".encode())
    return h.hexdigest()[:12]


def get(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def ask(url, model, messages, tokens, temperature=0.3):
    """One streamed request: time to first token, total, writing and reading speed."""
    body = {"model": model, "messages": messages, "max_tokens": tokens, "temperature": temperature, "seed": 1,
            "stream": True, "stream_options": {"include_usage": True}, "reasoning_effort": "none",
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    start, first, text, thought, usage = time.monotonic(), None, "", "", {}
    with urllib.request.urlopen(req, timeout=1200) as stream:
        for line in stream:
            line = line.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            d = json.loads(line[5:])
            usage = d.get("usage") or usage
            for choice in d.get("choices") or []:
                delta = choice.get("delta") or {}
                reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
                if (delta.get("content") or reasoning) and first is None:
                    first = time.monotonic()
                text += delta.get("content") or ""
                thought += reasoning
    end = time.monotonic()
    first = first or end
    out, prompt = usage.get("completion_tokens") or 0, usage.get("prompt_tokens") or 0
    return {"ttft": round(first - start, 2), "total": round(end - start, 2), "prompt": prompt, "text": text,
            "tok_s": round(out / max(end - first, 1e-3), 1), "read_tok_s": round(prompt / max(first - start, 1e-3)),
            "reasoning_chars": len(thought), "out": out}


def parallel_slots(model, path=None):
    """(parallel slots, -c) from the model's llama-swap command: slots default 1, ctx None when absent."""
    import yaml
    with open(path or CONFIG, encoding="utf-8") as fh:
        config = yaml.safe_load(fh) or {}
    macros, entry = config.get("macros") or {}, (config.get("models") or {}).get(model) or {}
    command = str(entry.get("cmd", ""))
    for name, value in macros.items():
        command = command.replace("${" + name + "}", str(value))
    mn = re.search(r"(?:--parallel|-np)(?:\s+|=)(\d+)", command)
    mc = re.search(r"(?:--ctx-size|-c)(?:\s+|=)(\d+)", command)
    return (int(mn.group(1)) if mn else 1), (int(mc.group(1)) if mc else None)


def measure_parallel(url, model, slots):
    """Short generation at 1, 2 and 4 concurrent chats (capped by the model's slots):
    distinct prompts so concurrent chats do not artificially share a KV prefix."""
    topics = ("lighthouses", "suspension bridges", "alpine glaciers", "mechanical watches")
    prompts = [[{"role": "user", "content": f"Write a continuous text about {t}, about 160 tokens, no list."}]
               for t in topics]
    out = {}
    for n in (1, 2, 4):
        if n > slots:
            continue
        start = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            xs = list(pool.map(lambda i: ask(url, model, prompts[i % len(prompts)], 160), range(n)))
        wall = max(time.monotonic() - start, 1e-3)
        out[str(n)] = {"per_chat": round(sum(x["tok_s"] for x in xs) / n, 1),
                       "aggregate": round(sum(x["out"] for x in xs) / wall, 1)}
    return out


def document(words, seed):
    """A new text every seed, so reading it is never served from the prompt cache."""
    r = random.Random(seed)
    vocabulary = ("server model queue memory card request lease daemon timer journal socket worker batch "
                  "cache token stream config unit signal retry limit report").split()
    return " ".join(f"{r.choice(vocabulary)}{'.' if i % 14 == 13 else ''}" for i in range(words))


def measure(url, model):
    res = {"writing": {}, "reasoning_chars": 0}
    loaded = any(m.get("model") == model for m in get(url + "/running").get("running", []))
    start, peak, done = time.monotonic(), [0], threading.Event()

    def watch():
        while not done.is_set():
            try:
                out = subprocess.run([NVSMI, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=10).stdout
                peak[0] = max(peak[0], int(out.split()[0]))
            except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
                return
            done.wait(1)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        ask(url, model, [{"role": "user", "content": "Hello"}], 8)
        if not loaded:                       # the first request of a model that was not running includes its load
            res["load_s"] = round(time.monotonic() - start)
        for name, prompt, tokens in WRITING:
            for _ in (1, 2):
                x = ask(url, model, [{"role": "user", "content": prompt}], tokens)
                res["writing"].setdefault(name, []).append(x["tok_s"])
                res["reasoning_chars"] = max(res["reasoning_chars"], x["reasoning_chars"])
        x = ask(url, model, [{"role": "user", "content": document(12000, time.time_ns()) + "\n\nSummarise in 15 points."}],
                700)
        res["long"] = {"read_tok_s": x["read_tok_s"], "prompt_tokens": x["prompt"], "ttft_s": x["ttft"]}
        res["long_writing"] = [x["tok_s"]]
        history = [{"role": "system", "content": "You are a coding agent. Answer briefly."},
                   {"role": "user", "content": "Project notes:\n\n" + document(14000, time.time_ns()) + "\n\nSay OK."}]
        turns = []
        for turn in range(11):
            if turn:
                history.append({"role": "user", "content": f"Tool output {turn}:\n" + document(220, turn) +
                                                           "\nNext step in one line."})
            x = ask(url, model, history, 48, 0)
            turns.append({"prompt": x["prompt"], "ttft": x["ttft"], "total": x["total"]})
            history.append({"role": "assistant", "content": x["text"] or "ok"})
        added = sorted(t["ttft"] for t in turns[1:])
        res["agent"] = {"requests": len(turns), "total_s": round(sum(t["total"] for t in turns), 1),
                        "first_s": turns[0]["ttft"], "first_prompt": turns[0]["prompt"],
                        "append_median_s": added[len(added) // 2], "append_max_s": added[-1], "turns": turns}
        r, right, wrong = random.Random(7), 0, []
        for i in range(40):
            a, b = r.randint(12, 99), r.randint(12, 99)
            x = ask(url, model, [{"role": "user", "content": f"[{i}] {a} x {b} ? Answer with the number only."}], 20, 0)
            line = re.sub(r"(?<=\d)[ \u202f\u00a0,.](?=\d{3}\b)", "", x["text"].strip().split("\n")[0])
            if str(a * b) in re.findall(r"\d+", line):
                right += 1
            else:
                wrong.append(f"{a}x{b}={a * b} [{x['text'][:40]!r}]")
        res["arith"] = {"ok": right, "n": 40, "wrong": wrong}
        slots, ctx = parallel_slots(model)
        res["parallel"] = {"slots": slots, "ctx": ctx, "chats": measure_parallel(url, model, slots)}
    finally:
        done.set()
        watcher.join()
    if peak[0]:
        res["vram_peak_gb"] = round(peak[0] / 1024, 1)
    for m in get(url + "/v1/models").get("data", []):
        if m.get("id") == model:
            res["name"] = m.get("name") or model
            res["context"] = (m.get("meta") or {}).get("n_ctx") or m.get("context_length")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="+")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--out", default="perf.json")
    ap.add_argument("--if-changed", action="store_true", help="skip models whose fingerprint did not change")
    ap.add_argument("--check", action="store_true", help="measure nothing, say which models changed")
    a = ap.parse_args(argv)
    try:
        with open(a.out, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = {}
    known = data.setdefault("models", {})
    old = [m for m in a.models if known.get(m, {}).get("fingerprint") != empreinte(m)]
    if a.check:
        print("to measure again:", ", ".join(old) or "none")
        return 1 if old else 0
    failed = 0
    for model in old if a.if_changed else a.models:
        print(time.strftime("%H:%M:%S"), "measuring", model, flush=True)
        fingerprint = empreinte(model)
        try:
            known[model] = {**measure(a.url, model), "fingerprint": fingerprint,
                            "measured": time.strftime("%Y-%m-%d %H:%M")}
        except (OSError, ValueError) as e:
            failed += 1
            known[model] = {**known.get(model, {}), "error": str(e)}
            print(f"{model} failed: {e}", file=sys.stderr)
        with open(a.out + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
        os.replace(a.out + ".tmp", a.out)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
