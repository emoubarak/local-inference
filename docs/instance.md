# Configuring an instance

The engine holds no machine-specific values. An instance is a config file (`~/.config/egpu/config.toml`, or
`$EGPU_CONFIG`), plus systemd units and llama-swap config that point at your clone. Keep secrets in a separate env file.
[config/egpu.example.toml](../config/egpu.example.toml) is a starting point.

`EGPU_HOME` moves the whole instance folder (`config.toml`, `page.json`); `egpu config` shows what is in effect.

## Sections

| Section | Keys |
|---|---|
| top level | `default`: the slot loaded when the card is free (else the first one) |
| `[llama_swap]` | `url`, `unit` |
| `[gpu]` | `nvidia_smi`, `name_match`, `cuda_marker`, `other_device_marker`, `boot_wait_s` |
| `[slots.NAME]` | `model`, `label`, `min_ram_gb`, `resume_ram_gb`, `pressure_gb`, `psi_grace_s`, `heavy`, `keep_free_gb`, `reclaim_on_demand`, `count_gpu_active` |
| `[aliases]` | old or short slot name = slot name |
| `[thresholds]` | `critical_gb`, `psi_full_pct`, `psi_ceiling_gb`, `pressure_s`, `reclaim_max_gb`, `reclaim_every_s`, `lease_quiet_s`, `preempt_s`, `owner_quiet_s`, `routine_wait_s`, `rest_s`, `gone_grace_s`, `step_s` |
| `[routine]` | `env` (variables naming a routines task in a process environment), `unit_regex` (its systemd unit in the cgroup) |
| `[reclaim]` | `exclude`: regex of cgroups never swapped out |
| `[kill]` | `patterns`: regexes of model processes to kill at the RAM floor, matched on "argv0 basename + arguments". Default: what llama-swap started on the card |
| `[sessions]` | `process_names`: parent processes that own a reservation (`release` without id), and where the agent guard stops climbing. Empty by default: name your agent programs |
| `[paths]` | `run`, `state`, `pin`, `meminfo`, `psi`, `cgroup`, `systemctl`, `systemd_run`, `journalctl`, `unit` |
| `notify_command` | top-level argument list: gets `{"tool", "title", "body", "url", "level"}` as JSON on stdin; `[notify] url` is used when it is not set or fails |
| `[notify]` | `url` (ntfy-style POST, `${VAR}` read from `env_file`), `env_file`, `host_name`, `boot_report_after_s`. Off without `url` |
| `[[guarded_agents]]`, `[agent_guard]` | Agents (running on the local model) that may not run, take, pin or auto. `name`, `match` (substring of the command line), `comm` (exact process name); `exempt`, `may_use_remote_models`, `remote_model_regex` |
| `[[borrow]]` | Exception to the guard for `run`: `command_regex`, and for a temporary script `script_contains`, `script_excludes` |
| `[compat.commands]`, `[compat.options]` | Other names for commands and options, for existing scripts |
| `[compat.json_keys]` | `engine = "old"` key names, added to `status --json` next to the engine's own |
| `[compat.json_values]` | `engine = "old"` values of `slot` and `wanted`, used under the old key names only |
| `[compat.rest_keys]` | Flat keys for a slot's rest, as templates: `until = "{slot}_until"`, `why = "{slot}_why"` |
| `compat.disk_keys` | `true`: state, pin and lease files are written and read with the old keys and values |
| `[compat.files]` | Old names of `state`, `pin`, `leases`, `busy`, `floor`, `refused`, `request` in the run directory, so reservations and pins taken before a change of engine stay valid |
| `[compat.observe]` | Old names of `model` and `state` in the observation passed to importers |
| `[compat.python]` | Extra function names for scripts that import `egpu`: `old = "engine_name"` |
| `[compat.constants]` | Extra module attributes those scripts read |

Most values also have an environment override (`EGPU_SWAP`, `EGPU_RUN`, `EGPU_MEMINFO`, `EGPU_NVSMI`, ...); see the
top of `egpu`.

## Routine reservations (owner quiet)

A reservation made inside a routines task (`ROUTINES_TASK` in its environment, or a cgroup matching
`[routine] unit_regex`) is a background reservation: it waits until the owner (the human using the machine) has left
the GPU alone for `owner_quiet_s` (30 min by default) before taking the card, and by default waits up to
`routine_wait_s` (12 h). While it waits for that quiet, the card stays the owner's: the local model keeps serving and
new loads are allowed. If the owner uses the GPU again (a local model request, a program outside reservations, or his
own reservation), the countdown starts over. Routine jobs holding `usage.lock` (tickets and other background tasks)
and other routine reservations do not count as the owner: a routine reservation still preempts them after `preempt_s`
and takes its turn in FIFO order among routines. A routine's llama-swap request is recognised by the per-pid marker
left by `plugins/pi/routine-request.ts` while a routines task's pi process waits for the model, or by the live client
connection of a routine script talking to llama-swap directly (agent CLIs such as opencode/claude/agy keep idle
connections open and are ignored); a request without one (or beyond the marked ones, e.g. a second busy slot) is the
owner's, even while a ticket holds `usage.lock`.
An owner reservation (`owner_quiet` 0) always goes before routine reservations. `--owner-quiet SECONDS` sets the delay
on `run`/`take` (0 disables it); without a routines task nothing changes.

## Measurements

`page/perf_bench.py` measures llama-swap models (writing, reading, agent session, multiplications, load time, peak
VRAM) into the `perf` file of the page. Run it under `egpu usage`, which waits for the card and lets llama-swap load
the model:

```
egpu usage -- python3 page/perf_bench.py --out ~/.local/share/egpu/perf.json --if-changed main-model fast-model
```

A measurements file may hold more fields (engine, quantization, quality tables, an upgrade log: `updates`, `gates`,
`quality`); another program can write it and name its own `perf_script`.

## Editor agents

- `plugins/pi/context-window.ts` and `plugins/opencode/context-window/` give pi and opencode the context window the
  local server really serves. Symlink the pi file into `~/.pi/agent/extensions/`; declare the opencode folder in its
  `plugins`. `PI_CONTEXT_WINDOW=0` / `OPENCODE_CONTEXT_WINDOW=0` disable them.
- `plugins/pi/bash-timeout.ts`: a default timeout for pi's bash tool (`PI_BASH_TIMEOUT_S`, 120).
- `plugins/pi/token-speed.ts`: live generation speed in pi's footer (tokens/s while streaming, then the final rate; `PI_TOKEN_SPEED=0` disables).
- `plugins/pi/local-model-wait.ts`: before a local request (and before compaction), waits until llama-swap has a GPU
  model ready, instead of failing with HTTP 500 while the card is lent to a reservation; shows why in the footer
  (`PI_LOCAL_WAIT=0` disables, `PI_LOCAL_WAIT_MIN=20` caps the wait).

## Page

Config: `~/.config/egpu/page.json` or `$EGPU_PAGE_CONFIG` ([example](../config/page.example.json)). Every key is
optional, and a part whose data is absent is not shown.

| Key | Meaning |
|---|---|
| `title`, `host`, `port`, `allowed_hosts` | Defaults: Local inference, 127.0.0.1, 8435. Accepted `Host` names beyond localhost |
| `llama_url`, `llama_swap_config`, `llama_swap_unit`, `egpu` | Where llama-swap and the arbiter are |
| `parallel` | `{"model": false \| {"note", "options": [{"np", "ctx", "kvu", "label", "sub"}]}}`: parallel-slot choices in a model's detail sheet (see below). Optional: without it, choices are generated for GPU `llama-server` commands with `-c >= 32768` (excluding `--embedding` and iGPU) |
| `groups` | The services listed: `id`, `kind` (`systemd`), `scope`, `unit`, `name`, `desc`, `links`, `readonly`, `private`, `noboot`; `llama` (URL, on the llama-swap item), `perf` (measurements file), `gen` (image/video catalog), `live` and `live_for` (show a CPU service in the diagram) |
| `levels` | Level spec applied to `perf`: groups of criteria and models |
| `perf_script` | Module with `empreinte(model)` that marks old measurements (default `page/perf_bench.py`) |
| `tools` | Other command line generators: `{"groups": [{"title", "kind", "models": [{"id", "name", "proc", "files", "use", "command", "speed", "size", "runs_on", "note"}]}]}` |
| `comfy_url`, `comfy_models_dir` | ComfyUI queue and model folder, for the catalog |
| `io` | `{"key": [[inputs], [outputs]]}` per library entry |
| `model_notes`, `hide_models` | `[[regex, text]]` shown per model; regex of models left out of the library |
| `agents`, `sessions_dir` | `{process name: label}` of agent programs, and a folder of `<pid>.json` session files (`cwd`, `procStart`) |
| `programs` | `[{"match": regex, "name": label}]` for command lines the diagram cannot name itself |
| `face_swap` | `{"name", "use", "dirs"}`: a library entry shown when the folders exist |
| `engines` | Process names counted as inference engines outside llama-swap |
| `gpu_label`, `igpu_label`, `series`, `timezone` | Labels, chart colours `[[model id, "s1"]]`, time zone of the times shown |
| `logos` | A JavaScript file that sets `window.LOGOS = {name: {d, c}}` (model and client logos; none shipped) |
| `icons_dir` | Folder with `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` |
| `hub_origin` | Origin of a page that frames this one and sends `{hub: "theme", theme}` messages. Off when empty |

`page.json` also has environment overrides: `EGPU_PAGE_HOST`, `EGPU_PAGE_PORT`, `EGPU_PAGE_HOSTS`, `EGPU_BIN`,
`EGPU_SWAP`.

`GET /api/status`, `GET /api/gpu-busy` (`{"busy": bool, "why": [...]}`, for clients that should pause while the card
does something else than serving a LLM), `GET /api/logs/ID`, and `POST /api/ID/ACTION[/MODEL]` with the header
`X-Services: 1`.

### Parallel chats (slots)

A GPU model whose `llama-server` command carries `-c >= 32768` (excluding `--embedding` and iGPU
helpers) gets a "Parallel chats" segmented control inside its detail sheet, no configuration needed
(plug-and-play): slots 1, 2, 4 (and the current count). When the command uses `-kvu` / `--kv-unified`,
multi-slot options keep `-kvu` and share the full KV pool dynamically (`256k shared`); without `-kvu`,
slots split `-c` equally (`pool / slots`, at least 8192 tokens per slot).
`parallel` in the page config overrides the generated choices per model (`false` hides the control;
each option takes `np`, `ctx`, optional `kvu`, `label`, `sub`). Choosing rewrites only that model's
`-np`/`-c`/`-kvu` in the llama-swap config (validated as YAML, previous text kept in
`<config>.parallel.bak`), restarts llama-swap and reloads the model if it was running; it refuses
while the model is answering a chat, and restores the previous config on failure. `POST
/api/llama/parallel/MODEL:NP[:kvu|:split]` — only declared/generated options are accepted, never free numbers.

The bench (`perf_bench.py`, and the instance audit that re-measures on fingerprint change) records
distinct prompts at 1/2/4 concurrent chats in each model's `parallel` section (per-chat and
aggregate tok/s); a slot or `-kvu` change alters the command, hence the fingerprint, hence the
re-measure. Clients that read the served window from the server (the pi and opencode plugins in
`plugins/`) follow a slot switch on their own: `/v1/models` reports the per-slot window (or the
shared pool size when `-kvu` is enabled).

## Python clients

`egpu` can be imported by path. The stable names are `available()`, `wait_available(seconds)`, `mark_busy()`,
`refuse_local_agent(what)` and `rundir()`; a client holds a shared `flock` on `rundir()/usage.lock` while it uses the
model.
