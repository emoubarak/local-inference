<div align="center">

# local-inference

**Arbitrate one NVIDIA GPU and host RAM between local LLMs (`llama-swap`) and every other GPU job on Linux.**

[![Tests](https://github.com/mahdidaemon/local-inference/actions/workflows/tests.yml/badge.svg)](https://github.com/mahdidaemon/local-inference/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-3a9bff)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3a9bff)
![Zero Dependencies](https://img.shields.io/badge/dependencies-stdlib%20only-30d158)

<p>
  <a href="#install">Quick Start</a> ·
  <a href="#use">Usage</a> ·
  <a href="#what-it-does">Features</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#scope">Scope</a>
</p>

<img src="docs/page.png" alt="local-inference status page showing active GPU model, reservations, RAM pressure, and benchmarks" width="100%">

</div>

---

**Give your GPU to a render, image/video generator, or game, and your local LLM comes back automatically when it finishes.**

`egpu` shares one GPU between local LLMs served by [llama-swap](https://github.com/mostlygeek/llama-swap) and everything
else that needs VRAM or RAM on a single Linux machine:

- **One command reserves the card:** `egpu run gpu -- command` waits for requests in flight, frees VRAM, runs your job, and reloads the default model afterwards.
- **Host RAM guard:** automatically unloads heavy models under memory pressure before the OOM killer fires.
- **Live web dashboard:** shows what holds the GPU/iGPU/CPU, who started it, and one-click load/unload controls.

## Requirements

Linux with systemd user services, Python 3.11 or later (standard library only), an NVIDIA GPU with `nvidia-smi`,
llama-swap, and llama.cpp servers (or another server that answers llama.cpp's `/slots`). PyYAML is optional: the page
uses it to read context sizes and image support from the llama-swap config, and `page/perf_bench.py` needs it.

## Install

```sh
git clone https://github.com/mahdidaemon/local-inference ~/local-inference
mkdir -p ~/.local/bin
ln -s ~/local-inference/egpu ~/.local/bin/egpu
mkdir -p ~/.config/egpu
cp ~/local-inference/config/egpu.example.toml ~/.config/egpu/config.toml   # set your llama-swap model ids
egpu install --enable      # systemd user units: the arbiter and the page (your config is never overwritten)
egpu doctor
```

Wrap each GPU model of llama-swap with `egpu launch SLOT --` ([example](examples/llama-swap.yaml)).

## Use

A reservation from start to end (run against a fake llama-swap and GPU):

```text
$ egpu status
GPU: main · wanted: main (loaded (no automatic switch))
RAM: 52.0 GB available · daemon: active
  25/12 02:13 loading main (52 GB available)
$ egpu run gpu --reason render \
    -- ./render.sh
[egpu] waiting: main being freed
[egpu] gpu reservation d2b71fc2 granted (render), 52 GB available
rendering with the whole card
[egpu] reservation d2b71fc2 released (exit 0): the daemon brings the model back
$ egpu status
...
  25/12 02:14 unloading main
  25/12 02:14 loading main (52 GB available)
```

```sh
egpu status                                   # who holds the card, what is wanted, free RAM
egpu run gpu --reason render -- ./render.sh   # the card for one command
id=$(egpu take ram --duration 1h); egpu release "$id"
egpu pin fast --duration 3h; egpu auto        # manual choice, then back to the default
egpu usage -- ./nightly-job.sh                # a job using the local model; yields to reservations
egpu serve                                    # the page on http://127.0.0.1:8435
```

`egpu --help` lists every verb.

## What it does

- Keeps a default model on the GPU; other declared models ("slots") load on demand or when pinned.
- `egpu run gpu -- command`: waits for requests in flight, empties the card, runs the command, then the model comes back.
  `egpu run ram -- command` does the same for host memory, evicting only the models marked as heavy.
- Refuses, from inside llama-swap, to load a model while the card is reserved or used by another CUDA program.
- Unloads a model when host RAM runs short, then keeps that slot off for a while (doubling each time). Under a hard
  floor it kills the model process without waiting for the request.
- Tells apart a crash from a clean unload by reading llama-swap's journal.
- pi and opencode plugins read the context window the loaded model really serves.
- A web page shows what runs on the card, the iGPU and the processor and who started it (a reservation, a service,
  a terminal, an agent session), with load, unload and automatic buttons, service start, stop and journal, and
  hardware use. With your own data files it also shows measured speeds, a level per model, and a catalog of installed
  image and video models. Warnings and the pinned model show as quiet inline lines, without banner boxes.

## Benchmarks

[`benchmarks/`](benchmarks/README.md) holds the local LLM speed tests run on the machine this tool was written for, from May to
December 2026: llama.cpp, Strata, NInfer, llamAmpere and others, on an RTX 3080 20 GB, an RTX 3060 Ti 8 GB and a Radeon 780M.

| Model on the RTX 3080 20 GB | Engine | Prose | Code | Prompt read |
|---|---|---:|---:|---:|
| Qwen4-35B-A3B | Strata | 197-202 t/s | 284-294 t/s | 5,188 t/s |
| Muse Glimmer 1.5 30B | llamAmpere | 78-83 t/s | 143-166 t/s | 1,083 t/s |
| Mistral 5 Nano 95B | Strata | 89-90 t/s | 66-69 t/s | 2,747 t/s |
| Qwen3.8-Flash-Next 180B | Strata | 79-114 t/s | 144-167 t/s | 2,113 t/s |

## Configuration

`~/.config/egpu/config.toml` (and `page.json` for the page), or the same files in the folder `EGPU_HOME`, or the file
named by `EGPU_CONFIG` (`EGPU_PAGE_CONFIG` for the page). Every setting: [docs/instance.md](docs/instance.md).

## Scope

- Owns the GPU and RAM reservations of one machine, unloading under RAM pressure, and the status page.
- Does not serve models or download them. llama-swap and llama.cpp do the serving.
- Needs Linux, systemd user services, `nvidia-smi` and llama-swap.

## Works with

Each one is optional.

- ComfyUI if present: its queue and models in the catalog. Without it, the catalog is absent.
- pi and opencode if present: the plugins of `plugins/`, the only harness-specific code.
- Your notifier through `notify_command`, or an ntfy-style `[notify] url`, if set. Without them, no alert.

## Data sources

Links checked 2026-12-24.

- GPU and its processes: local `nvidia-smi`.
- Memory, processes and locks: local `/proc`.
- Models: the local [llama-swap](https://github.com/mostlygeek/llama-swap) HTTP API.
- Services and logs: local `systemctl` and `journalctl`.
- Speeds, levels and catalog: your data files, the ComfyUI queue and model folder.
- Alerts, if set: your `notify_command`, else an HTTP POST to `[notify] url` in the [ntfy](https://docs.ntfy.sh/publish/) format.

## Tests

`python3 -m unittest discover -s tests`: the arbiter runs against a fake llama-swap, a fake `/proc/meminfo`, fake
`nvidia-smi` and `systemctl`, and a simulated clock; the page server and the diagram logic are tested the same way.
No GPU or systemd needed; CI runs the same command, and `node --test plugins/context-window/context.test.mjs`.

## Design choices

- One state file on tmpfs and one transition lock: the daemon and the commands share them, and each step does at most
  one action.
- A reservation is a `flock` held by a live process, so a crashed owner releases it. Programs started by `egpu run`
  live in a systemd scope that is stopped with the reservation.
- One refusal rule serves llama-swap's guard, the daemon and pins, so one never loads what another refuses.
- No automatic switching between declared models: what is loaded stays until a client or a pin asks for another.
- The arbiter reads only the `is_processing` flag of `/slots`, never request contents.

## Limits

- One arbitrated GPU. A second device (an integrated GPU) is ignored, recognised by a marker in the model command.
- The thresholds in the example come from one machine (20 GB card, 64 GB of RAM). Measure yours.
- The page has no authentication and can start and stop services. It binds 127.0.0.1; publish it only behind a private network or proxy.
- RAM reclaim needs cgroup v2 with `memory.reclaim` and swap.

## License

MIT
