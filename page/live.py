"""What is running right now and who started it: the source of the page's diagram. Every program shown exists in
/proc (or in llama-swap's /running); its owner is read from its systemd unit: llama-swap, an egpu reservation, a
service, an agent session's terminal, or a hand-started command. configure() receives the page config."""
import glob, json, os, re, subprocess, time, urllib.request

CFG = {}
LLAMA_UNIT = "llama-swap.service"
ENGINES = {"llama-server", "llama-cli", "llama-bench", "strata", "maya-ik2", "nemo-speech"}


def configure(cfg):
    global CFG, LLAMA_UNIT, LLAMA_CONFIG
    CFG = cfg
    LLAMA_UNIT = cfg.get("llama_swap_unit", "llama-swap.service")
    LLAMA_CONFIG = path(cfg.get("llama_swap_config", "~/.config/llama-swap/config.yaml"))


def path(p):
    return os.path.expanduser(p) if p else ""


def agents():
    """{process name: label} of the agent programs that can start models, e.g. {"claude": "Claude"}."""
    return CFG.get("agents", {})


def _read(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return b""

def argv(pid):
    return [x.decode("utf-8", "replace") for x in _read(f"/proc/{pid}/cmdline").split(b"\0") if x]

def ppid(pid):
    s = _read(f"/proc/{pid}/stat")
    try:
        return int(s.rsplit(b")", 1)[1].split()[1])
    except (IndexError, ValueError):
        return 0

def ticks(pid):
    s = _read(f"/proc/{pid}/stat")
    try:
        f = s.rsplit(b")", 1)[1].split()
        return int(f[11]) + int(f[12]), int(f[19])
    except (IndexError, ValueError):
        return None

def started(pid):
    t = ticks(pid)
    m = re.search(rb"^btime (\d+)", _read("/proc/stat"), re.M)
    return int(m.group(1)) + t[1] / os.sysconf("SC_CLK_TCK") if t and m else None

def unit(pid):
    cg = _read(f"/proc/{pid}/cgroup").decode("utf-8", "replace").strip().splitlines()
    parts = [p for p in (cg[-1].split("::", 1)[-1].split("/") if cg else []) if p.endswith((".service", ".scope"))]
    return parts[-1] if parts else ""

def amdgpu_mib(pids):
    seen = {}
    for p in pids:
        for f in glob.glob(f"/proc/{p}/fdinfo/*"):
            t = _read(f)
            if b"drm-driver:\tamdgpu" not in t:
                continue
            cid = re.search(rb"drm-client-id:\s+(\d+)", t)
            seen[cid.group(1) if cid else f] = sum(int(x) for x in re.findall(rb"drm-memory-(?:vram|gtt):\s+(\d+) KiB", t))
    return round(sum(seen.values()) / 1024) or None

def comm(pid):
    return _read(f"/proc/{pid}/comm").strip().decode("utf-8", "replace")

def rss_go(pid):
    s = _read(f"/proc/{pid}/status")
    kb = sum(int(x) for x in re.findall(rb"^Rss(?:Anon|Shmem):\s+(\d+)", s, re.M))
    return round(kb * 1024 / 1e9, 1)

def children_map():
    out = {}
    for d in glob.glob("/proc/[0-9]*"):
        p = int(os.path.basename(d))
        out.setdefault(ppid(p), []).append(p)
    return out

def tree(root, kids):
    out, todo = [], [root]
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.append(p)
        todo.extend(kids.get(p, []))
    return out

_cpu_seen = {}

def cpu_busy(pid):
    t, now = ticks(pid), time.monotonic()
    if not t:
        return None
    key, old = (pid, t[1]), _cpu_seen.get(pid)
    _cpu_seen[pid] = (key, t[0], now)
    if not old or old[0] != key or not 1 <= now - old[2] <= 30:
        return None
    return (t[0] - old[1]) / os.sysconf("SC_CLK_TCK") / (now - old[2])

def agent_sessions():
    """{pid: (process name, project)} of running agent sessions: from [sessions_dir] files and from /proc."""
    out, root = {}, path(CFG.get("sessions_dir"))
    for f in glob.glob(os.path.join(root, "*.json")) if root else []:
        n = os.path.basename(f)[:-5]
        if not n.isdigit() or not os.path.exists(f"/proc/{n}"):
            continue
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            continue
        t = ticks(n)
        if d.get("procStart") and t and str(t[1]) != str(d["procStart"]):
            continue
        out[int(n)] = (comm(n), project(d.get("cwd") or ""))
    for d in glob.glob("/proc/[0-9]*") if agents() else []:
        n = os.path.basename(d)
        if int(n) in out or comm(n) not in agents():
            continue
        try:
            name = project(os.readlink(f"{d}/cwd"))
        except OSError:
            name = ""
        out[int(n)] = (comm(n), name)
    return out


def project(cwd):
    return os.path.basename(cwd.rstrip("/")) or "~"

def _session(pid, sessions):
    v = (sessions or {}).get(pid)
    kind, name = v if isinstance(v, tuple) else (comm(pid), v)
    if name is None:
        try:
            name = project(os.readlink(f"/proc/{pid}/cwd"))
        except OSError:
            name = ""
    brand = agents().get(kind) or kind.capitalize() or "Agent"
    return {"kind": kind, "label": f"{brand} · {name}" if name else brand}


def owner(pid, sessions, leases):
    u = unit(pid)
    m = re.fullmatch(r"egpu-([0-9a-f]{8})\.scope", u)
    if m:
        b = next((x for x in leases if x.get("id") == m.group(1)), None)
        if b:
            return lease_owner(b, sessions, leases)
    p = pid
    for _ in range(40):
        if p <= 1:
            break
        if p in sessions or comm(p) in agents():
            return _session(p, sessions)
        p = ppid(p)
    if u.endswith(".service"):
        if u.startswith("user@"):
            return {"kind": "hand", "label": "Started by hand"}
        return {"kind": "service", "label": u[:-len(".service")]}
    if u.startswith("tmux-spawn"):
        hits = [_session(s, sessions) for s in sessions if unit(s) == u]
        if hits:
            kinds = {h["kind"] for h in hits}
            kind = sorted(kinds)[0]
            brand = agents().get(kind) or kind.capitalize()
            names = sorted({h["label"].split(" · ", 1)[-1] for h in hits})
            return {"kind": kind, "label": f"{brand} · " + " or ".join(names)}
        return {"kind": "hand", "label": "Terminal"}
    return {"kind": "hand", "label": "Started by hand"}

def lease_owner(b, sessions, leases):
    s = int(b.get("session") or 0)
    if s and (s in sessions or comm(s) in agents()):
        return _session(s, sessions)
    h = int(b.get("holder") or 0)
    return owner(h, sessions, []) if h and os.path.exists(f"/proc/{h}") else {"kind": "hand", "label": "Started by hand"}

def program(args):
    a = [x for x in args if x]
    if not a:
        return "Unknown program"
    txt = " ".join(a)
    for rule in CFG.get("programs", []):          # [{"match": regex on the command line, "name": label}]
        if re.search(rule["match"], txt):
            return rule["name"]
    if "comfyui" in txt.lower() and any(os.path.basename(x) == "main.py" for x in a):
        return "ComfyUI"
    for i, x in enumerate(a[:-1]):
        if x in ("-m", "--model", "--native") and a[i + 1].endswith((".gguf", ".safetensors")):
            return re.sub(r"(-00001-of-\d+)?\.(gguf|safetensors)$", "", os.path.basename(a[i + 1]))
    script = next((os.path.basename(x) for x in a[1:] if x.endswith((".py", ".sh"))), "")
    exe = os.path.basename(a[0])
    return script if script and re.match(r"python|bash|sh$|env$|uv$", exe) else exe

def lease_command(b):
    a = argv(int(b.get("holder") or 0))
    return a[a.index("--") + 1:] if "--" in a else []

def slots_busy(proxy):
    try:
        with urllib.request.urlopen(proxy.rstrip("/") + "/slots", timeout=1.5) as r:
            s = json.load(r)
        return any(bool(x.get("is_processing")) for x in s) if isinstance(s, list) else None
    except Exception:
        return None

def comfy_state(catalog):
    try:
        with urllib.request.urlopen(CFG.get("comfy_url", "http://127.0.0.1:8188") + "/queue", timeout=1.5) as r:
            q = json.load(r)
        run, wait = q.get("queue_running") or [], q.get("queue_pending") or []
        files = set()
        for job in run:
            graph = next((x for x in job if isinstance(x, dict) and any(isinstance(v, dict) and "class_type" in v for v in x.values())), {})
            for node in graph.values():
                if isinstance(node, dict):
                    files.update(str(v) for v in (node.get("inputs") or {}).values() if isinstance(v, str) and v.endswith((".safetensors", ".gguf")))
    except Exception:
        return None
    return {"running": len(run), "waiting": len(wait), "models": comfy_models(files, catalog)}

def comfy_models(files, catalog):
    hits, short = [], {os.path.basename(f) for f in files}
    for g in (catalog or {}).get("groups", []):
        for m in g.get("models", []):
            mains = [os.path.basename(f) for f in m.get("files", [])]
            if mains and all(f in short for f in mains if f in mains[:1] or f.endswith("adapter.safetensors")):
                hits.append((len(mains), m["name"]))
            u = m.get("uncensored") or {}
            if u.get("files") and os.path.basename(u["files"][0]) in short:
                hits.append((9, u.get("name") or m["name"]))
    hits.sort(reverse=True)
    return [hits[0][1]] if hits else []

def clients():
    try:
        out = subprocess.run(["ss", "-Htnpi", "state", "established", f"( dport = :{port_of(CFG.get('llama_url', '')) or 8080} )"], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return sorted(active_peers(out) - {os.getpid()})

def active_peers(out):
    pids = set()
    for bloc in re.split(r"\n(?=\S)", out):
        snd, rcv = re.search(r"lastsnd:(\d+)", bloc), re.search(r"lastrcv:(\d+)", bloc)
        last_s, last_r = int(snd.group(1)) if snd else 0, int(rcv.group(1)) if rcv else None
        first = "bytes_received:" not in bloc and "bytes_sent:" in bloc
        if last_r is None or first or last_s < last_r or last_r < 3000:
            pids |= {int(p) for p in re.findall(r"pid=(\d+)", bloc)}
    return pids

def short(name):
    n = (name or "").split(" (")[0].split(":")[0].split(", ")[0]
    n = re.sub(r" (Q\d\w*|abliterated|MTP)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()

def engine(name, cmd=""):
    if "ninfer-serve" in (cmd or ""):
        return "NInfer-all"
    m = re.search(r"\b(Strata|NInfer(?:-all)?|maya-ik2|TensorFold|llamAmpere)\b", name or "")
    return m.group(1) if m else "llamAmpere" if "llamampere" in (cmd or "").lower() else "llama.cpp"

def _main_pid(u):
    try:
        out = subprocess.run(["systemctl", "--user", "show", "-p", "MainPID", "--value", u], capture_output=True, text=True, timeout=3).stdout
        return int(out.strip() or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0

def port_of(proxy):
    m = re.search(r":(\d+)", proxy or "")
    return m.group(1) if m else ""

def events_of(events, start):
    if not start or not events or events[0][0] > start:
        return None
    return [m for t, m in events if t >= start - 60]

def resting(e):
    return next((r.get("why") or f"{slot_label(e, k)} is resting" for k, r in (e.get("rest") or {}).items()), "")


def slot_label(e, slot):
    return (e.get("slots") or {}).get(slot, slot)


def rtx_why(model, egpu, events=None, sessions=None):
    """(owner, why) of the model on the arbitrated card."""
    e = egpu or {}
    auto = {"kind": "auto", "label": "Automatic"}
    if not e:
        return {"kind": "service", "label": "llama-swap"}, "started by unknown: the arbiter is not answering"
    pin, want, default = e.get("pin"), e.get("wanted"), e.get("default")
    name = next((s for s, m in (e.get("models") or {}).items() if m == model), None)
    leases = e.get("leases") or []
    granted = next((b for b in leases if b.get("granted") and b.get("type") == "gpu"), None)
    if granted:
        return {"kind": "lease", "lease": granted}, "loaded inside a reservation"
    if pin and pin.get("slot") == name:
        why, s = pin.get("reason") or "", int(pin.get("session") or 0)
        if s and (s in (sessions or {}) or comm(s) in agents()):
            return _session(s, sessions), "pinned"
        return {"kind": "hand", "label": "Pinned from this page" if why == "Local inference page" else "Pinned by hand"}, ""
    if want == "none":
        return auto, "making room for a reservation" if leases else "making room"
    if not name:
        return {"kind": "hand", "label": "Loaded by hand"}, ""
    ram = any(b.get("type") == "ram" for b in leases)
    cause = "RAM is reserved" if ram else resting(e) or "RAM is low"
    last = next((m for m in reversed(events or ()) if m.startswith(f"loading {name} ")), "")
    client = events is not None and not last          # egpu did not load it: a client asked llama-swap
    own = {"kind": "client", "label": "Asked by a client"} if client else auto
    if name == want or not want:
        return own, "default model" if name == default and not client else ""
    other = slot_label(e, want)
    if ram:
        return own, f"{other} takes over while RAM is reserved"
    if want == default:
        return own, f"giving way to {other}"
    return own, f"{other} takes over: {cause}"


_preload = (0.0, [])

def preloaded():
    global _preload
    p = LLAMA_CONFIG
    try:
        t = os.stat(p).st_mtime
        if t != _preload[0]:
            import yaml
            with open(p, encoding="utf-8") as fh:
                c = yaml.safe_load(fh)
            _preload = (t, ((c.get("hooks") or {}).get("on_startup") or {}).get("preload") or [])
    except Exception:
        return []
    return _preload[1]

_asked = {}

def remember_client(key, active, ready, since):
    if key not in _asked and len(active) == 1 and (not ready or (since and time.time() - since < 30)):
        (label, kind), = active.items()
        _asked[key] = {"kind": kind, "label": label}
        for k in [k for k in _asked if k != key][:-20]:
            del _asked[k]
    return _asked.get(key)

def snapshot(llama, gpu, catalog, services):
    egpu = (llama or {}).get("egpu") or {}
    leases = egpu.get("leases") or []
    events = [(float(t), str(m)) for t, m in egpu.get("log") or []]
    sessions = agent_sessions()
    kids = children_map()
    root = _main_pid(LLAMA_UNIT)
    ours = set(tree(root, kids)) if root else set()
    vram = {}
    for p in (gpu or {}).get("procs") or []:
        try:
            vram[int(p["pid"])] = float(p["mem"])
        except (TypeError, ValueError):
            vram[int(p["pid"])] = None
    nodes, seen, ts = [], set(), tools()

    def who(pid):
        return owner(pid, sessions, leases)

    def node(**k):
        o = k.get("owner") or {}
        if o.get("kind") == "lease":
            k["owner"] = lease_owner(o["lease"], sessions, leases)
        nodes.append(k)

    user_pids = [p for p in clients() if p not in ours]
    cl = {}
    for p in user_pids:
        o = who(p)
        cl[f"{program(argv(p))} in a terminal" if o["kind"] == "hand" else o["label"]] = o["kind"]
    for m in (llama or {}).get("running") or []:
        port = port_of(m.get("proxy"))
        srv = [p for p in ours if port and any(x.split("=", 1)[-1] == port for x in argv(p))] if port else []
        branch = sorted({x for p in srv for x in tree(p, kids)})
        seen.update(branch)
        top = min(srv, default=0)
        rtx = m.get("gpu") != "igpu"
        if rtx:
            own, why = rtx_why(m["id"], egpu, events_of(events, started(top) if top else None), sessions)
            gpu_mo = sum(v for p, v in vram.items() if p in branch and v)
        else:
            own, gpu_mo = {"kind": "client", "label": "Asked by a client"}, amdgpu_mib(branch) or 0
            if m["id"] in preloaded() and root and top and abs((started(top) or 0) - (started(root) or 0)) < 120:
                own = {"kind": "auto", "label": "Automatic"}
            why = f"unloads after {round(m['ttl'] / 60)} min idle" if m.get("ttl") else ""
        ready = m.get("state") == "ready"
        busy = slots_busy(m["proxy"]) if ready and m.get("proxy") else False
        if busy is None:
            c = [cpu_busy(p) for p in branch]
            busy = any(x and x > .5 for x in c) if any(x is not None for x in c) else None
        node(id="llama:" + m["id"], name=short(m.get("name") or m["id"]), engine=m.get("engine") or engine(m.get("name")), where="rtx" if rtx else "igpu", kind=use_of(m.get("name"))[0],
             state=("working" if busy else "ready" if busy is not None else "unknown") if ready else (m.get("state") or "starting"), owner=own, why=why,
             vram_mib=gpu_mo or None, ram_gb=round(sum(rss_go(p) for p in branch), 1) if branch else None,
             since=started(top) if top else None, model=m["id"],
             clients=[{"label": k, "kind": v} for k, v in sorted(cl.items())] if busy and rtx else [])
        if rtx and own["kind"] == "client":
            asked = remember_client((m["id"], round(started(top) or 0)), cl, ready, started(top))
            if asked:
                nodes[-1]["owner"] = asked
                nodes[-1]["why"] = "asked through llama-swap" + (f" · {why}" if why else "")

    for pid in sorted(p for p in vram if p in ours and p not in seen and os.path.exists(f"/proc/{p}")):
        seen.add(pid)
        node(id=f"pid:{pid}", name=program(argv(pid)), engine="llama-swap is not answering" if (llama or {}).get("error") else "llama-swap",
             where="rtx", state="unknown", owner={"kind": "service", "label": "llama-swap"}, why="", vram_mib=vram[pid],
             ram_gb=rss_go(pid) or None, since=started(pid), model=None, clients=[])

    for pid in sorted(vram):
        a = argv(pid)
        if pid in ours or pid in seen or not a:
            continue
        name = program(a)
        n = {"id": f"pid:{pid}", "name": name, "engine": "", "where": "rtx", "state": "ready", "owner": who(pid), "why": "",
             "vram_mib": vram[pid], "ram_gb": rss_go(pid) or None, "since": started(pid), "model": None, "clients": []}
        if name == "ComfyUI":
            c = comfy_state(catalog)
            n["engine"] = "images & video"
            if c:
                n["state"] = "working" if c["running"] else "ready"
                n["models"] = c["models"]
                n["why"] = ", ".join(c["models"]) + (f" · {c['waiting']} waiting" if c["waiting"] else "")
        elif tool_of(a, ts):
            _t, kind, m = tool_of(a, ts)
            n.update(name=m["name"], engine=m["command"], kind=kind, tool=m["id"], state="working")
        else:
            b = next((b for b in leases if unit(pid) == f"egpu-{b['id']}.scope"), None)
            cmd = program(lease_command(b)) if b and lease_command(b) else ""
            n["engine"] = "face swap" if name == face_name() else f"started by {cmd}" if cmd and cmd != name else "outside llama-swap"
            c = cpu_busy(pid)
            n["state"] = "working" if (gpu or {}).get("util", "0") not in ("0", "", None) and (c or 0) > .05 else "ready"
        seen.add(pid)
        nodes.append(n)

    known = {_main_pid(it["unit"]) for it in services}
    for pid in sorted(p for ch in kids.values() for p in ch):
        if pid in ours or pid in seen or pid in known or comm(pid) not in CFG.get("engines", ENGINES):
            continue
        mib = amdgpu_mib([pid])
        seen.add(pid)
        node(id=f"pid:{pid}", name=program(argv(pid)), engine=f"{comm(pid)}, outside llama-swap", where="igpu" if mib and mib > 200 else "cpu",
             state="working" if (cpu_busy(pid) or 0) > .2 else "ready", owner=who(pid), why="", vram_mib=mib if mib and mib > 200 else None,
             ram_gb=rss_go(pid) or None, since=started(pid), model=None, clients=[])

    for pid in sorted(p for ch in kids.values() for p in ch):
        x = None if pid in seen or pid in ours else tool_of(argv(pid), ts)
        if x:
            seen.add(pid)
            node(id=f"pid:{pid}", name=x[2]["name"], engine=x[2]["command"], kind=x[1], tool=x[2]["id"], where="cpu", state="working",
                 owner=who(pid), why="", vram_mib=None, ram_gb=rss_go(pid) or None, since=started(pid), model=None, clients=[])

    for b in leases:
        if not b.get("granted"):
            continue
        u = f"egpu-{b['id']}.scope"
        if b.get("type") == "gpu" and any(n["where"] == "rtx" for n in nodes):
            continue
        cmd = lease_command(b)
        node(id="lease:" + b["id"], name="GPU reserved" if b["type"] == "gpu" else "RAM reserved", engine=program(cmd) if cmd else "",
             where="rtx" if b["type"] == "gpu" else "ram", state="reserved", owner={"kind": "lease", "lease": b}, why="",
             vram_mib=None, ram_gb=None, since=b.get("start"), model=None, clients=[])

    for it in services:
        if it.get("active") != "active":
            continue
        pid = _main_pid(it["unit"])
        c = cpu_busy(pid) if pid else None
        node(id="unit:" + it["unit"], name=it["live"], engine=it.get("live_for", ""), where="cpu",
             state="working" if c and c > .2 else "ready", owner={"kind": "service", "label": "Service"}, why="",
             vram_mib=None, ram_gb=rss_go(pid) if pid else None, since=started(pid) if pid else None, model=None, clients=[])

    waiting = []
    for b in leases:
        if not b.get("granted"):
            cmd = lease_command(b)
            waiting.append({"id": b["id"], "type": b["type"], "owner": lease_owner(b, sessions, leases),
                            "what": program(cmd) if cmd else "", "since": b.get("start")})
    names = {b["id"]: lease_owner(b, sessions, leases)["label"] for b in leases}
    return {"nodes": nodes, "waiting": waiting, "leases": names, "next": next_step(egpu, nodes),
            "guard": egpu.get("daemon")}

def next_step(egpu, nodes):
    e = egpu or {}
    want, now, default, rest = e.get("wanted"), e.get("gpu"), e.get("default"), e.get("rest") or {}
    if not e or e.get("daemon") is False or not want:
        return None
    if want == "none":
        for slot, r in rest.items():
            if not e.get("leases") and now is None and r.get("until", 0) > time.time():
                return {"model": slot_label(e, slot), "not_before": r["until"], "when": "when there is enough RAM"}
        return None
    if want != now:
        return {"model": slot_label(e, want), "not_before": (rest.get(want) or {}).get("until"),
                "when": "when the current request ends (pinned or reservation)" if want != default else "when the card is empty"}
    return None


USES = [("embed", "Embeddings", r"embedding"), ("small", "Small tasks", r"llm tool")]

def use_of(name):
    return next(((k, t) for k, t, r in USES if re.search(r, name or "", re.I)), ("chat", "Chat"))

def llama_use(name):
    """One line on what a model is for: [model_notes] = [[regex on the llama-swap name, text], ...]."""
    return next((text for pattern, text in CFG.get("model_notes", []) if re.search(pattern, name or "", re.I)), "Chat model")


def uncensored(name):
    return bool(re.search(r"ablit|uncensored", name or "", re.I))

def tools():
    try:
        with open(path(CFG.get("tools")), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return []
    return [(g["title"], g["kind"], m) for g in d["groups"] for m in g["models"] if all(os.path.exists(os.path.expanduser(f)) for f in m["files"])]

def tool_of(args, ts):
    head = [os.path.basename(a) for a in args[:3]]
    if not head or head[0] in ("bash", "sh", "egpu"):
        return None
    return next((x for x in ts if x[2]["proc"][0] in head and all(a in args for a in x[2]["proc"][1:])), None)

IO_KIND = {"chat": (["text"], ["text"]), "small": (["text"], ["text"]),
           "embed": (["text"], ["numbers"]), "voice": (["audio"], ["text"]), "image": (["text"], ["image"]),
           "video": (["text", "image"], ["video", "audio"]), "sound": (["text"], ["audio"]), "imgtool": (["image"], ["image"]),
           "face": (["video"], ["video"])}

LLAMA_CONFIG = os.path.expanduser("~/.config/llama-swap/config.yaml")
_vision = {"mtime": None, "ids": set()}
_NINFER = re.compile(r"(?:^|[\s/])ninfer(?:-serve)?(?=\s|$)", re.I)
_VISION_ON = re.compile(r"(?:^|\s)--vision(?=\s|$)", re.I)

def vision_ids(config=None):
    config = config or LLAMA_CONFIG
    try:
        mt = os.path.getmtime(config)
    except OSError:
        return set()
    if _vision["mtime"] == mt:
        return _vision["ids"]
    ids = set()
    try:
        import yaml
        models = (yaml.safe_load(open(config, encoding="utf-8")) or {}).get("models") or {}
    except Exception:
        models = {}
    for mid, m in models.items():
        cmd = " ".join(str((m or {}).get("cmd", "")).split())
        if _VISION_ON.search(cmd):
            ids.add(mid); continue
        if _NINFER.search(cmd):
            continue                                  # NInfer reads images only with --vision
        if re.search(r"(^|\s)--mmproj\s", cmd):
            ids.add(mid); continue
        cfg = re.search(r"--config\s+(\S+\.json)", cmd)
        if cfg:
            f = cfg.group(1).strip("\"'")
            cd = re.search(r"\bcd\s+(\S+)", cmd)
            if not os.path.isabs(f) and cd:
                f = os.path.join(cd.group(1).strip("\"'"), f)
            try:
                if (json.load(open(os.path.expanduser(f), encoding="utf-8")) or {}).get("vision"):
                    ids.add(mid)
            except (OSError, ValueError):
                pass
    _vision.update(mtime=mt, ids=ids)
    return ids

_ctx = {"mtime": None, "ctx": {}}
_CTX = re.compile(r"(?:^|[\s\[\"',])(?:-c|--ctx-size|--max-context|--ctx|--context)[\"',]?[\s=,]+[\"']?(\d{3,})")

def contexts(config=None):
    config = config or LLAMA_CONFIG
    try:
        mt = os.path.getmtime(config)
    except OSError:
        return {}
    if _ctx["mtime"] == mt:
        return _ctx["ctx"]
    out = {}
    try:
        import yaml
        models = (yaml.safe_load(open(config, encoding="utf-8")) or {}).get("models") or {}
    except Exception:
        models = {}
    for mid, m in models.items():
        cmd = " ".join(str((m or {}).get("cmd", "")).split())
        hit = _CTX.search(cmd)
        cfg = re.search(r"--config\s+(\S+\.json)", cmd)
        if not hit and cfg:
            f = cfg.group(1).strip("\"'")
            cd = re.search(r"\bcd\s+(\S+)", cmd)
            if not os.path.isabs(f) and cd:
                f = os.path.join(cd.group(1).strip("\"'"), f)
            try:
                hit = _CTX.search(json.dumps((json.load(open(os.path.expanduser(f), encoding="utf-8")) or {}).get("args") or ""))
            except (OSError, ValueError):
                pass
        if hit:
            out[mid] = int(hit.group(1))
    _ctx.update(mtime=mt, ctx=out)
    return out

def io_of(key, kind):
    i, o = CFG.get("io", {}).get(key) or IO_KIND.get(kind) or ([], [])
    if key.startswith("llama:") and key[6:] in vision_ids() and "image" not in i:
        i = [*i, "image"]
    return {"in": i, "out": o}

def face_name():
    return (CFG.get("face_swap") or {}).get("name", "Live face swap")


def library(llama, catalog, services, nodes):
    up = {n["model"] for n in nodes if n.get("model")}
    rows = {}

    def add(title, kind, **m):
        m["io"] = io_of(m["key"], kind)
        rows.setdefault(title, {"title": title, "kind": kind, "models": []})["models"].append(m)

    for m in (llama or {}).get("models") or []:
        hidden = CFG.get("hide_models")
        if m.get("gpu") == "auto" or (hidden and re.search(hidden, m.get("name") or "", re.I)):
            continue
        rtx = m["gpu"] == "rtx"
        kind, title = use_of(m["name"])
        add(title, kind, key="llama:" + m["id"], name=short(m["name"]), on=m["id"] in up, llama=m["id"], igpu=not rtx,
            nc=uncensored(m["name"]), ctx=contexts().get(m["id"]), ctx_live=m.get("ctx") if m["id"] in up else None,
            info={"Model": m["name"], "Use": llama_use(m["name"]), "Runs on": CFG.get("igpu_label", "iGPU") if not rtx else CFG.get("gpu_label", "GPU") + (" + processor" if "CPU" in m["name"] and kind == "chat" else "")})
    busy = {x for n in nodes for x in n.get("models") or []}
    for g in (catalog or {}).get("groups", []):
        title = short(g["title"])
        kind = "video" if title.lower().startswith("video") else "image"
        for m in g.get("models", []):
            if m.get("installed"):
                add(title, kind, key="comfy:" + m["id"], name=short(m["name"]), on=m["name"] in busy,
                    info={k: v for k, v in {"Model": m["name"], "Use": m.get("role"), "Speed": m.get("speed"), "Size": f"{m['size_gb']} GB" if m.get("size_gb") else "",
                                            "Command": m.get("comfy_gen"), "Note": m.get("note")}.items() if v})
            u = m.get("uncensored") or {}
            if u.get("installed"):
                n = u.get("name") or m["name"]
                add(title, kind, key="comfy:" + m["id"] + ":nc", name=short(n), on=n in busy, nc=True, broken=bool(u.get("broken")),
                    info={k: v for k, v in {"Model": n, "Use": u.get("role") or (m.get("role") + ", uncensored version" if m.get("role") else "Same as the normal version, without refusals"), "Command": u.get("comfy_gen"), "Note": u.get("note")}.items() if v})
    face = CFG.get("face_swap")                       # {"dirs": [...], "use": text}: shown when the folders exist
    if face and all(os.path.isdir(path(d)) for d in face.get("dirs", [])):
        add("Face swap", "face", key="face", name=face_name(), on=any(n["name"] == face_name() for n in nodes),
            info={"Use": face.get("use", "")})
    for s in services:
        add("Voice", "voice", key="unit:" + s["unit"], name=s["live"], on=s.get("active") == "active", info={"Use": s.get("live_for", ""), "Runs on": "Processor"})
    for title, kind, m in tools():
        add(title, kind, key="tool:" + m["id"], name=m["name"], on=any(n.get("tool") == m["id"] for n in nodes),
            info={k: v for k, v in {"Use": m["use"], "Command": m["command"], "Speed": m["speed"], "Size": m["size"], "Runs on": m["runs_on"], "Note": m["note"]}.items() if v})
    for r in rows.values():
        r["models"].sort(key=lambda x: not x["on"])
    order = ["chat", "image", "video", "small", "embed", "imgtool", "face", "sound", "voice"]
    return sorted(rows.values(), key=lambda r: order.index(r["kind"]))

def _measure(v, perf):
    if not (isinstance(v, str) and v.startswith("perf:")):
        return v
    for k in v[5:].split("."):
        perf = perf.get(k) if isinstance(perf, dict) else None
    if isinstance(perf, dict):
        return [perf["ok"], perf["n"]] if perf.get("n") else None
    return sum(perf) / len(perf) if isinstance(perf, list) and perf else perf or None

def levels(spec, perf):
    out = {}
    for g in spec.get("groups", []):
        vals = {}
        for key, m in g["models"].items():
            p = ((perf or {}).get("models") or {}).get(key.split(":", 1)[1]) or {}
            vals[key] = {c["id"]: _measure(m.get(c["id"]), {} if p.get("error") else p) for c in g["criteria"]}
        shared = {c["id"] for c in g["criteria"] if all(o[c["id"]] is not None for o in vals.values())}
        score = {}
        for key, v in vals.items():
            parts, rows = {"quality": [], "speed": []}, []
            for c in g["criteria"]:
                x, unit = v[c["id"]], c.get("unit", "")
                if x is None:
                    rows.append({"label": c["label"], "text": "not measured", "share": None, "kind": c["kind"]}); continue
                if isinstance(x, list):
                    share, text = x[0] / x[1], f"{x[0]:g}/{x[1]:g}"
                else:
                    known = [o[c["id"]] for o in vals.values() if o[c["id"]] is not None]
                    share = min(known) / x if c.get("low") else x / max(known)
                    text = f"{x:.0f}" if x >= 100 else f"{x:.3g}"
                    text += unit if unit == "%" else " " + unit if unit else ""
                if c["id"] in shared:
                    parts[c["kind"]].append(share)
                rows.append({"label": c["label"], "text": text, "share": round(share, 3), "kind": c["kind"],
                             **({} if c["id"] in shared else {"note": "not in the level: not measured for every model"})})
            q, s = (sum(parts[k]) / len(parts[k]) if parts[k] else None for k in ("quality", "speed"))
            if q is None and s is None:
                continue
            score[key] = (1 if q is None else q) * (.5 + .5 * (1 if s is None else s))
            out[key] = {"group": g["title"], "why": g["models"][key].get("why", ""), "source": g.get("source", ""), "rows": rows}
        best = max(score.values()) if len(score) > 1 else 0
        for key in score:
            if best:
                out[key]["level"] = max(.5, round(score[key] / best * 10) / 2)
            else:
                out.pop(key)
        out.update({k: {"group": g["title"], "unrated": why, "rows": []} for k, why in (g.get("unrated") or {}).items()})
    return out
