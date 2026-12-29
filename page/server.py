#!/usr/bin/env python3
"""The Local inference page: the diagram of what runs on the GPU, the iGPU and the processor and who started it,
llama-swap models (load, unload), the egpu arbiter, services (start, stop, journal), hardware, and, when configured,
benchmarks, levels and an image/video model catalog. Everything machine-specific comes from the page config
($EGPU_PAGE_CONFIG or ~/.config/egpu/page.json, see docs/instance.md). The browser only sends a configured id and a
known action. It has no authentication: keep it on 127.0.0.1 or a private network."""
import datetime, importlib.util, json, os, re, sys, threading, time, urllib.parse, urllib.request, zoneinfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True
DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
import live                                                       # noqa: E402
import units                                                      # noqa: E402
from units import run                                             # noqa: E402


def path(p):
    return os.path.expanduser(p) if p else ""


def load_config():
    home = os.environ.get("EGPU_HOME") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "egpu")
    file = os.environ.get("EGPU_PAGE_CONFIG") or os.path.join(os.path.expanduser(home), "page.json")
    try:
        with open(file, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        sys.exit(f"unreadable page config {file}: {e}")


CFG = load_config()
PORT = int(os.environ.get("EGPU_PAGE_PORT") or CFG.get("port", 8435))
HOST = os.environ.get("EGPU_PAGE_HOST") or CFG.get("host", "127.0.0.1")
ALLOWED_HOSTS = {HOST, "127.0.0.1", "localhost", *CFG.get("allowed_hosts", []),
                 *filter(None, os.environ.get("EGPU_PAGE_HOSTS", "").split(","))}
TITLE = CFG.get("title", "Local inference")
LLAMA_URL = os.environ.get("EGPU_SWAP") or CFG.get("llama_url", "http://127.0.0.1:8080")
EGPU = path(os.environ.get("EGPU_BIN") or CFG.get("egpu")) or os.path.join(os.path.dirname(DIR), "egpu")
RAISON = "Local inference page"
live.configure({**CFG, "llama_url": LLAMA_URL})

DEFAULT_GROUPS = [{"title": "Model services", "items": [
    {"id": "llama", "kind": "systemd", "scope": "user", "unit": "llama-swap.service", "name": "Model server (llama-swap)",
     "desc": "Local OpenAI-compatible API, loads the requested model", "llama": LLAMA_URL},
    {"id": "egpu", "kind": "systemd", "scope": "user", "unit": "egpu.service", "name": "GPU arbiter (egpu)",
     "desc": "Default model, reservations, RAM pressure"}]}]


def config():
    return {"groups": CFG.get("groups") or DEFAULT_GROUPS}


def items():
    return {it["id"]: it for g in config()["groups"] for it in g["items"]}


def llama_cmds():
    """Model id -> command line (macros replaced), and the selector ids. Empty when unreadable."""
    try:
        import yaml
        cfg = yaml.safe_load(open(live.LLAMA_CONFIG)) or {}
        macros = cfg.get("macros", {}) or {}
        cmds = {}
        for mid, m in (cfg.get("models") or {}).items():
            cmd = str((m or {}).get("cmd", ""))
            for k, v in macros.items():
                cmd = cmd.replace("${" + k + "}", str(v))
            cmds[mid] = cmd
        return cmds, list((cfg.get("selectors") or {}).keys())
    except Exception:
        return {}, []


def llama_gpus():
    cmds, selectors = llama_cmds()
    out = {mid: "rtx" if "CUDA0" in cmd else ("igpu" if "Vulkan0" in cmd or cmd.rstrip().endswith(" igpu") else "rtx")
           for mid, cmd in cmds.items()}
    for sid in selectors:
        out[sid] = "auto"
    return out


NP_RE = re.compile(r"(?:--parallel|-np)(?:\s+|=)(\d+)")
CTX_RE = re.compile(r"(?:--ctx-size|-c)(?:\s+|=)(\d+)")
KVU_RE = re.compile(r"(?:^|\s)(?:--kv-unified|-kvu)(?=\s|$)")


def cmd_parallel(cmd):
    """(parallel slots, -c value, kv_unified) of a server command: slots default to 1, ctx to None."""
    mn, mc = NP_RE.search(cmd or ""), CTX_RE.search(cmd or "")
    return (int(mn.group(1)) if mn else 1), (int(mc.group(1)) if mc else None), bool(KVU_RE.search(cmd or ""))


def _ctx_label(n):
    return f"{n // 1024}k" if n >= 1024 else str(n)


def _parallel_sub(np_, ctx, kvu):
    if np_ <= 1:
        return _ctx_label(ctx)
    return f"{_ctx_label(ctx)} shared" if kvu else f"{_ctx_label(ctx // np_)} each"


def parallel_options(model, cmd, gpu=""):
    """Parallel-slot choices for a model, or None: nothing to switch on this command.

    An instance may declare them in the page config (`parallel`: per model, `false` to hide, or
    `note` and `options` of {"np", "ctx", "kvu", "label", "sub"}). Plug-and-play default: skips
    iGPU/embedding helpers and commands under 32k context; preserves `-kvu` (`--kv-unified`) when
    present so multi-slot options share the full KV pool instead of slicing `-c`."""
    np_now, ctx_now, kvu_now = cmd_parallel(cmd)
    declared_map = CFG.get("parallel") or {}
    if model in declared_map and not declared_map[model]:
        return None
    declared = declared_map.get(model) or {}
    opts = []
    for o in declared.get("options") or []:
        try:
            n, c = int(o["np"]), int(o["ctx"])
            kvu = bool(o["kvu"]) if "kvu" in o else (kvu_now if n > 1 else False)
            opts.append({
                "np": n, "ctx": c, "kvu": kvu,
                "label": str(o.get("label") or f"{n} chat{'s' if n > 1 else ''}"),
                "sub": str(o.get("sub") or _parallel_sub(n, c, kvu)),
            })
        except (KeyError, TypeError, ValueError):
            pass
    if not opts:
        if gpu == "igpu" or "--embedding" in (cmd or "") or not ctx_now or ctx_now < 32768:
            return None
        for n in sorted({1, 2, 4, np_now}):
            use_kvu = kvu_now
            if use_kvu or ctx_now // n >= 8192:
                opts.append({
                    "np": n, "ctx": ctx_now, "kvu": use_kvu,
                    "label": f"{n} chat{'s' if n > 1 else ''}",
                    "sub": _parallel_sub(n, ctx_now, use_kvu),
                })
    if len(opts) < 2:
        return None
    return {"current": {"np": np_now, "ctx": ctx_now, "kvu": kvu_now},
            "options": opts, "note": str(declared.get("note") or "")}


def rewrite_parallel(text, model, np_, ctx, kvu=None):
    """The llama-swap config text with one model's -np/-c/(optional -kvu) set to the chosen option.

    Scoped to the model's own block; a missing flag is inserted after the other one. Validates the
    resulting YAML before returning. Raises ValueError when the block or both flags are absent."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, l in enumerate(lines) if re.match(rf"\s*{re.escape(model)}:\s*(#.*)?$", l)), None)
    if start is None:
        raise ValueError(f"model {model} not in the llama-swap config")
    indent = len(lines[start]) - len(lines[start].lstrip())
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) <= indent:
            end = i
            break
    block = lines[start:end]
    code_idx = [i for i, l in enumerate(block) if not l.lstrip().startswith("#")]
    seg = "".join(block[i] for i in code_idx)

    seg, n_np = NP_RE.subn(lambda m: m.group(0)[:-len(m.group(1))] + str(np_), seg, count=1)
    seg, n_ctx = CTX_RE.subn(lambda m: m.group(0)[:-len(m.group(1))] + str(ctx), seg, count=1)
    if not n_np and n_ctx:
        seg, n_np = CTX_RE.subn(lambda m: m.group(0) + f" -np {np_}", seg, count=1)
    if not n_ctx and n_np:
        seg, n_ctx = NP_RE.subn(lambda m: m.group(0) + f" -c {ctx}", seg, count=1)
    if not n_np or not n_ctx:
        raise ValueError(f"no -np/-c pair to rewrite for {model}")
    if kvu is True and not KVU_RE.search(seg):
        seg = NP_RE.sub(lambda m: m.group(0) + " -kvu", seg, count=1)
    elif kvu is False:
        cleaned = []
        for ln in seg.splitlines(keepends=True):
            indent_len = len(ln) - len(ln.lstrip(" \t"))
            head, body = ln[:indent_len], ln[indent_len:]
            body = re.sub(r"[ \t]+(?:--kv-unified|-kvu)(?=\s|$)", "", body)
            body = re.sub(r"^(?:--kv-unified|-kvu)(?:[ \t]+|$)", "", body)
            cleaned.append(head + body)
        seg = "".join(cleaned)
    new_code = seg.splitlines(keepends=True)
    if len(new_code) != len(code_idx):
        raise ValueError(f"unexpected line count rewriting {model}")
    for pos, ln in zip(code_idx, new_code):
        block[pos] = ln
    out = "".join(lines[:start] + block + lines[end:])
    try:
        import yaml
        if not isinstance(yaml.safe_load(out), dict):
            raise ValueError("rewritten config is not a YAML mapping")
    except Exception as e:
        raise ValueError(f"invalid YAML after rewrite: {e}") from e
    return out


def _model_busy(base_url, model):
    """True when the loaded model is answering: switching would cut that chat."""
    try:
        with urllib.request.urlopen(base_url + "/running", timeout=5) as r:
            running = json.load(r).get("running", [])
        proxy = next((m.get("proxy") for m in running if m.get("model") == model), None)
        if not proxy:
            return False
        with urllib.request.urlopen(proxy.rstrip("/") + "/slots", timeout=5) as r:
            return any(bool(s.get("is_processing")) for s in json.load(r))
    except Exception:
        return False


def _model_running(base_url, model):
    try:
        with urllib.request.urlopen(base_url + "/running", timeout=5) as r:
            return any(m.get("model") == model for m in json.load(r).get("running", []))
    except Exception:
        return False


def _write(path_, text):
    tmp = path_ + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        mode = os.stat(path_).st_mode & 0o777
    except OSError:
        mode = 0o644
    os.chmod(tmp, mode)
    os.replace(tmp, path_)


def _wait_healthy(base_url, model, seconds=180):
    """Poll the model's health until llama-swap (just restarted) loads it, or the deadline passes."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if llama_get(base_url, f"/upstream/{urllib.parse.quote(model)}/health")[0] == 0:
            return True
        time.sleep(3)
    return False


def _wait_server(base_url, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if llama_get(base_url, "/v1/models")[0] == 0:
            return True
        time.sleep(1)
    return False


def set_parallel(base_url, model, np_, kvu_mode=None):
    """Apply a declared parallel option: rewrite -np/-c/-kvu, restart llama-swap, reload if running.

    Restores the previous config when the server or model does not come back."""
    cmds, _ = llama_cmds()
    gpus = llama_gpus()
    par = parallel_options(model, cmds.get(model, ""), gpus.get(model, ""))
    want_kvu = True if kvu_mode == "kvu" else (False if kvu_mode == "split" else None)
    opt = par and next((o for o in par["options"]
                        if o["np"] == np_ and (want_kvu is None or bool(o["kvu"]) is want_kvu)), None)
    if not opt:
        return 400, "Unknown parallel option (not declared for this model)."
    if par["current"] == {"np": opt["np"], "ctx": opt["ctx"], "kvu": opt["kvu"]}:
        return 0, f"{model} already serves {opt['label']} ({opt['sub']})."
    if _model_busy(base_url, model):
        return 400, "The model is answering a chat; switch again when it is idle."
    was_running = _model_running(base_url, model)
    path_ = live.LLAMA_CONFIG
    try:
        text = open(path_, encoding="utf-8").read()
        new = rewrite_parallel(text, model, opt["np"], opt["ctx"], opt["kvu"])
    except (OSError, ValueError) as e:
        return 500, f"{type(e).__name__}: {e}"
    unit = getattr(live, "LLAMA_UNIT", "llama-swap.service")
    backup = path_ + ".parallel.bak"
    try:
        _write(backup, text)
        _write(path_, new)
        rc, _ = run(["systemctl", "--user", "restart", unit], 60)
        ok = rc == 0 and (_wait_healthy(base_url, model) if was_running else _wait_server(base_url))
    except OSError:
        ok = False
    if not ok:
        try:
            _write(path_, text)
            run(["systemctl", "--user", "restart", unit], 60)
            if was_running:
                _wait_healthy(base_url, model)
        except OSError:
            pass
        return 500, f"{model} did not come back with {opt['label']}; previous config restored ({backup})."
    return 0, f"{model}: {opt['label']} ({opt['sub']}) — server restarted{', model reloaded' if was_running else ''}."

def zone():
    name = CFG.get("timezone")
    return zoneinfo.ZoneInfo(name) if name else None


def shown_timer(ts):
    """A systemd timestamp (host time) as the same "Day date time" text in the configured time zone."""
    tz, m = zone(), re.search(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", ts or "")
    if not tz or not m:
        return ts
    t = datetime.datetime.strptime(m.group(0), "%Y-%m-%d %H:%M:%S").astimezone(tz)
    return t.strftime("%a %Y-%m-%d %H:%M:%S")


def shown_times(text):
    """The HH:MM the arbiter writes in its reasons (host time), in the configured time zone."""
    tz = zone()
    if not tz or not isinstance(text, str):
        return text

    def convert(m):
        t = datetime.datetime.now().replace(hour=int(m.group(1)), minute=int(m.group(2))).astimezone(tz)
        return t.strftime("%H:%M")
    return re.sub(r"\b([01]\d|2[0-3]):([0-5]\d)\b", convert, text)


def egpu_etat():
    """What the arbiter does (egpu status --json), or None."""
    rc, out = run([sys.executable, EGPU, "status", "--json"], 15)
    try:
        d = json.loads(out) if rc == 0 else None
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    d["reason"] = shown_times(d.get("reason"))
    for rest in (d.get("rest") or {}).values():
        rest["why"] = shown_times(rest.get("why"))
    return d


def gpu_busy_non_llm(d):
    """True when the card is held by something other than an LLM: a granted gpu reservation or a foreign CUDA program.
    A ram reservation, or a gpu reservation still waiting, lets the LLM serve. Read by clients that should pause."""
    if not isinstance(d, dict):
        return None
    why = [f"reservation {b.get('reason') or b.get('id')}" for b in d.get("leases") or []
           if b.get("type") == "gpu" and b.get("granted")]
    why += [f"program {n}" for _, n in d.get("foreign") or []]
    return {"busy": bool(why), "why": why}


def llama_info(base_url):
    def get(path):
        with urllib.request.urlopen(base_url + path, timeout=3) as r:
            return json.load(r)
    try:
        gpus = llama_gpus()
        running = [{"id": m["model"], "name": m.get("name") or m["model"], "state": m.get("state"),
                    "gpu": gpus.get(m["model"], ""), "proxy": m.get("proxy"), "ttl": m.get("ttl"),
                    "engine": live.engine(m.get("name"), m.get("cmd"))}
                   for m in get("/running").get("running", [])]
        cmds, _ = llama_cmds()
        models = []
        for m in get("/v1/models").get("data", []):
            entry = {"id": m["id"], "name": m.get("name") or m["id"], "gpu": gpus.get(m["id"], ""), "ctx": m.get("context_length")}
            par = parallel_options(m["id"], cmds.get(m["id"], ""), gpus.get(m["id"], ""))
            if par:
                entry["parallel"] = par
            models.append(entry)
        return {"running": running, "models": models, "egpu": egpu_etat()}
    except Exception as e:
        return {"error": str(e), "egpu": egpu_etat()}

def llama_post(base_url, path):
    try:
        req = urllib.request.Request(base_url + path, method="POST", data=b"")
        with urllib.request.urlopen(req, timeout=60) as r:
            return 0, r.read().decode()[:200]
    except Exception as e:
        return 1, str(e)

def llama_get(base_url, path):
    try:
        with urllib.request.urlopen(base_url + path, timeout=600) as r:
            return 0, r.read().decode()[:200]
    except Exception as e:
        return 1, str(e)

_gpu_cache = (0.0, None)

def gpu():
    global _gpu_cache
    if time.monotonic() - _gpu_cache[0] < 4 and _gpu_cache[1] is not None:
        return _gpu_cache[1]
    r = _gpu()
    _gpu_cache = (time.monotonic(), r)
    return r

def _gpu():
    q = "name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,pcie.link.gen.current,pcie.link.gen.max,pcie.link.width.current,pstate"
    rc, out = run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"], 10)
    if rc:
        return {"error": "eGPU missing or NVIDIA driver unavailable"}
    try:
        v = [x.strip() for x in out.splitlines()[0].split(",")]
    except IndexError:
        return {"error": "nvidia-smi is not responding"}
    if len(v) < 10:
        return {"error": "unexpected nvidia-smi output"}
    _, full = run(["nvidia-smi", "-q"], 10)

    def field(label):
        for l in full.splitlines():
            if l.strip().startswith(label):
                return l.split(":", 1)[1].strip()
    _, procs = run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader,nounits"], 10)
    return {
        "name": v[0], "temp": v[1], "util": v[2], "mem_used": v[3], "mem_total": v[4], "power": v[5],
        "gen": v[6], "gen_max": v[7], "width": v[8], "pstate": v[9],
        "replays": field("Replays Since Reset"), "rollovers": field("Replay Number Rollovers"),
        "procs": [{"pid": p.split(",")[0].strip(), "name": os.path.basename(p.split(",")[1].strip()),
                   "mem": p.split(",")[2].strip()} for p in procs.splitlines() if p.count(",") == 2],
    }

_cache_lock = threading.Lock()

def _amd_card_dir():
    root = "/sys/class/drm"
    try:
        for c in sorted(os.listdir(root)):
            d = os.path.join(root, c, "device")
            v = os.path.join(d, "vendor")
            if os.path.exists(os.path.join(d, "mem_info_vram_used")) and os.path.exists(v):
                if open(v).read().strip() == "0x1002":
                    return d
    except OSError:
        pass
    return None

def _igpu():
    d = _amd_card_dir()
    if not d:
        return {"error": "no AMD iGPU found"}

    def rd(f):
        try:
            return int(open(os.path.join(d, f)).read().strip())
        except (OSError, ValueError):
            return None

    return {"name": CFG.get("igpu_label", "iGPU"), "util": rd("gpu_busy_percent"),
            "vram_used": rd("mem_info_vram_used"), "vram_total": rd("mem_info_vram_total"),
            "gtt_used": rd("mem_info_gtt_used"), "gtt_total": rd("mem_info_gtt_total")}

def _ram():
    try:
        raw = dict((l.split(":", 1)[0], int(l.split(":", 1)[1].split()[0]) * 1024)
                   for l in open("/proc/meminfo") if ":" in l)
    except (OSError, ValueError):
        return {"error": "memory unreadable"}
    total, avail = raw.get("MemTotal", 0), raw.get("MemAvailable", 0)
    st, sf = raw.get("SwapTotal", 0), raw.get("SwapFree", 0)
    used = total - avail
    return {"name": "RAM", "used": used, "total": total,
            "pct": round(100 * used / total) if total else 0,
            "swap_used": st - sf, "swap_total": st}

_cpu_prev = None

def _cpu():
    global _cpu_prev
    try:
        p = [int(x) for x in open("/proc/stat").readline().split()[1:]]
    except (OSError, ValueError):
        return {"error": "processor unreadable"}
    idle = p[3] + (p[4] if len(p) > 4 else 0)
    total = sum(p)
    pct = None
    if _cpu_prev:
        dt, di = total - _cpu_prev[1], idle - _cpu_prev[0]
        pct = round(100 * (dt - di) / dt) if dt > 0 else 0
    _cpu_prev = (idle, total)
    try:
        la = [float(x) for x in open("/proc/loadavg").read().split()[:3]]
    except (OSError, ValueError):
        la = [0.0, 0.0, 0.0]
    nc = os.cpu_count() or 1
    return {"name": "Processor", "pct": pct, "load1": la[0], "load5": la[1], "load15": la[2], "ncpu": nc}

def _procs(n=4):
    _, out = run(["ps", "-eo", "rss=,pcpu=,comm=", "--sort=-rss"], 5)
    rows = []
    for l in out.splitlines()[:n]:
        p = l.split(None, 2)
        if len(p) == 3 and p[0].isdigit():
            rows.append({"name": p[2].strip(), "rss": int(p[0]) * 1024, "cpu": float(p[1])})
    return rows

_link_rate = {"1": 0.25, "2": 0.5, "3": 0.985, "4": 1.969, "5": 3.938, "6": 7.877}

def _link():
    g = gpu()
    if g.get("error"):
        return {"error": g["error"]}
    try:
        gbs = round(_link_rate.get(str(g.get("gen_max")), 0) * int(g.get("width")), 2)
    except (TypeError, ValueError):
        gbs = 0
    return {"gen": g.get("gen_max"), "width": g.get("width"), "gbs": gbs,
            "gen_now": g.get("gen"), "width_now": g.get("width")}

_hw_cache = (0.0, None)

def hardware():
    global _hw_cache
    if time.monotonic() - _hw_cache[0] < 4 and _hw_cache[1] is not None:
        return _hw_cache[1]
    with _cache_lock:
        if time.monotonic() - _hw_cache[0] < 4 and _hw_cache[1] is not None:
            return _hw_cache[1]
        r = {"igpu": _igpu(), "ram": _ram(), "cpu": _cpu(), "procs": _procs(), "link": _link()}
        _hw_cache = (time.monotonic(), r)
    return r

_perf_cache = {}

def script():
    """The module that fingerprints a model's setup (empreinte), to mark old measurements as outdated."""
    return path(CFG.get("perf_script")) or os.path.join(DIR, "perf_bench.py")


def perf_ref(file):
    file = path(file)
    try:
        d = json.load(open(file, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"error": str(e)}
    t, emp = _perf_cache.get(file, (0, {}))
    if time.monotonic() - t > 60:
        emp = {}
        try:
            spec = importlib.util.spec_from_file_location("perf_script", script())
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            for m in d.get("models", {}):
                try:
                    emp[m] = mod.empreinte(m)
                except Exception:          # a retired model has no entry left: the others are still checked
                    pass
        except Exception as e:
            emp = {"_error": str(e)}
        _perf_cache[file] = (time.monotonic(), emp)
    for m, v in d.get("models", {}).items():
        if m in emp:
            v["stale"] = emp[m] != v.get("fingerprint")
    return d

COMFY_MODELS = path(CFG.get("comfy_models_dir", "~/ComfyUI/models"))

def gen_catalog(file):
    try:
        txt = open(path(file), encoding="utf-8").read()
        d = json.loads(txt)
    except (OSError, ValueError) as e:
        return {"error": str(e)}
    ok = lambda fs: bool(fs) and all(os.path.isfile(os.path.join(COMFY_MODELS, f)) for f in fs)
    for g in d.get("groups", []):
        for m in g.get("models", []):
            m["installed"] = ok(m.get("files"))
            u = m.get("uncensored")
            if u:
                u["installed"] = ok(u.get("files"))
                u["downloading"] = any(os.path.isfile(os.path.join(COMFY_MODELS, f + ".part")) for f in u.get("files", []))
    for m in d.get("shared", []):
        m["installed"] = ok(m.get("files"))
    return d

def status():
    groups, llama, catalog, services = [], None, None, []
    for g in config()["groups"]:
        out = []
        for it in g["items"]:
            s = dict(it)
            s.update(units.unit_state(it["scope"], it["unit"]))
            s["job_failed"] = units.job_failed(it["scope"], it["unit"])
            s["next"] = shown_timer(s.get("next"))
            if it.get("llama"):
                if s["active"] == "active":
                    s["llama_info"] = llama_info(it["llama"])
                llama = s.get("llama_info") or llama_info(it["llama"])
            if it.get("perf"):
                s["perf"] = perf_ref(it["perf"])
            if it.get("gen"):
                catalog = s["gen"] = gen_catalog(it["gen"])
            if it.get("live"):
                services.append(s)
            out.append(s)
        groups.append({"title": g["title"], "fold": g.get("fold", False), "items": out})
    hw = dict(hardware())
    if llama is not None:
        hw["llama"] = llama
    g = gpu()
    return {"groups": groups, "gpu": g, "hardware": hw, "live": live_state(llama, g, catalog, services)}

def model_levels():
    """Levels: the configured spec applied to the measured perfs. An unreadable file removes the levels, not the page."""
    spec = CFG.get("levels")
    perf = next((it["perf"] for it in items().values() if it.get("perf")), None)
    if not spec or not perf:
        return {}
    try:
        with open(path(spec), encoding="utf-8") as a, open(path(perf), encoding="utf-8") as b:
            return live.levels(json.load(a), json.load(b))
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        return {}


_live_cache = (0.0, None)
_live_lock = threading.Lock()

def live_state(llama, g, catalog, services):
    global _live_cache
    with _live_lock:
        if time.monotonic() - _live_cache[0] < 4 and _live_cache[1] is not None:
            return _live_cache[1]
        try:
            d = live.snapshot(llama, g, catalog, services)
            d["library"] = live.library(llama, catalog, services, d["nodes"])
            d["levels"] = model_levels()
        except Exception as e:
            d = {"error": f"{type(e).__name__}: {e}", "nodes": [], "waiting": [], "library": []}
        _live_cache = (time.monotonic(), d)
    return d

def act(it, action, arg=None):
    if it.get("llama") and action == "parallel":
        parts = (arg or "").split(":")
        model = parts[0]
        n = parts[1] if len(parts) > 1 else ""
        mode = parts[2] if len(parts) > 2 and parts[2] in ("kvu", "split") else None
        try:
            return set_parallel(it["llama"], model, int(n), mode)
        except ValueError:
            return 400, "Unknown parallel option."
    if it.get("llama") and action in ("load", "unload", "auto"):
        # card models go through egpu, which keeps the choice instead of undoing it, and waits for the request
        slots = {m: s for s, m in ((egpu_etat() or {}).get("models") or {}).items()}
        if action in ("load", "unload") and arg in slots:
            return run([sys.executable, EGPU, "pin", slots[arg] if action == "load" else "none", "--reason", RAISON], 30)
        if action == "unload" and llama_gpus().get(arg) == "rtx":
            return run([sys.executable, EGPU, "pin", "none", "--reason", RAISON], 30)
        if action == "auto":
            return run([sys.executable, EGPU, "auto", "--lift"], 30)
        if action == "unload":
            # one model only: unloading everything would also drop the permanent ones (embeddings)
            if arg not in [m["id"] for m in llama_info(it["llama"]).get("running", [])]:
                return 400, "This model is not loaded."
            return llama_post(it["llama"], f"/api/models/unload/{urllib.parse.quote(arg)}")
        if arg not in [m["id"] for m in llama_info(it["llama"]).get("models", [])]:
            return 400, "Unknown model."
        return llama_get(it["llama"], f"/upstream/{arg}/health")
    return units.act(it, action)


def optional(key):
    """An instance file to inline, or ""."""
    try:
        with open(path(CFG.get(key)), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def page():
    read = lambda name: open(os.path.join(DIR, name), encoding="utf-8").read()
    html = read("index.html")
    front = {k: CFG[k] for k in ("timezone", "hub_origin", "gpu_label", "igpu_label", "series") if k in CFG}
    front_js = f"window.CONFIG={json.dumps(front)};".replace("</", "<\\/")
    html = html.replace("<title>Services</title>", f"<title>{TITLE}</title>")
    html = html.replace("<h1>Services</h1>", f"<h1>{TITLE}</h1>")
    html = html.replace("<!--HEAD-->", f"<script>{front_js}{optional('logos')}</script><script>{read('picker.js')}</script><style>\n{read('ai.css')}</style>")
    html = html.replace("<!--TOP-->", '<section id="hardware" aria-label="Hardware diagram"></section>')
    html = html.replace("<!--DIALOGS-->", '''<dialog id="hwdetail" aria-labelledby="hw-detail-title" tabindex="-1"><header class="dlg-head"><b id="hw-detail-title"></b><button type="button" onclick="document.getElementById('hwdetail').close()">Close</button></header><div id="hw-detail-body" tabindex="-1"></div></dialog><dialog id="bench" aria-labelledby="bench-title" tabindex="-1"><header class="dlg-head"><b id="bench-title">Benchmarks</b><button type="button" onclick="document.getElementById('bench').close()">Close</button></header><div class="tabs" id="bench-tabs" role="tablist" aria-label="Benchmarks"></div><div id="bench-body" role="tabpanel" tabindex="0"></div></dialog>''')
    html = html.replace("<!--HOOKS-->", f"<script>\n{read('ai.js')}</script>")
    return html.replace("/*INITIAL*/null", json.dumps(status()).replace("</", "<\\/"))


def static_files():
    out = {p: (os.path.join(DIR, "favicon.svg"), "image/svg+xml") for p in ("/favicon.svg", "/favicon.ico")}
    out["/manifest.webmanifest"] = (os.path.join(DIR, "manifest.webmanifest"), "application/manifest+json")
    for name in ("Geist.woff2", "GeistMono.woff2"):
        fp = os.path.join(DIR, "fonts", name)
        if os.path.isfile(fp):
            out["/fonts/" + name] = (fp, "font/woff2")
    icons = path(CFG.get("icons_dir"))
    for name in ("icon-192.png", "icon-512.png", "icon-maskable-512.png") if icons else ():
        out["/icons/" + name] = (os.path.join(icons, name), "image/png")
    return out


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _host_ok(self):
        return (self.headers.get("Host") or "").split(":")[0] in ALLOWED_HOSTS

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except Exception as e:
            try:
                self._send(500, {"error": f"{type(e).__name__}: {e}"})
            except Exception:
                pass

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "host refused"})
        if self.path in ("/", "/index.html"):
            return self._send(200, page().encode(), "text/html; charset=utf-8")
        if self.path in static_files():
            f, ctype = static_files()[self.path]
            return self._send(200, open(f, "rb").read(), ctype)
        if self.path == "/api/status":
            return self._send(200, status())
        if self.path == "/api/gpu-busy":
            r = gpu_busy_non_llm(egpu_etat())
            return self._send(200 if r else 503, r or {"error": "egpu etat unavailable"})
        if self.path.startswith("/api/logs/"):
            it = items().get(self.path.split("/")[3])
            if not it:
                return self._send(404, {"error": "unknown"})
            return self._send(200, {"logs": units.logs(it)})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "host refused"})
        if self.headers.get("X-Services") != "1":
            return self._send(403, {"error": "refused"})
        parts = self.path.split("/")
        if len(parts) < 4 or parts[1] != "api":
            return self._send(404, {"error": "not found"})
        it = items().get(parts[2])
        if not it:
            return self._send(404, {"error": "unknown service"})
        code, out = act(it, parts[3], urllib.parse.unquote(parts[4]) if len(parts) > 4 else None)
        if code in (400, 403):
            return self._send(code, {"error": out})
        self._send(200 if code == 0 else 500, {"ok": code == 0, "output": out})

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    print(f"{TITLE} on http://{HOST}:{PORT}", flush=True)
    ThreadingHTTPServer.request_queue_size = 128
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
