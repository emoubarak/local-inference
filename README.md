# local-inference

`egpu` shares one GPU between local LLMs served by [llama-swap](https://github.com/mostlygeek/llama-swap) and everything
else that wants the card (image and video generation, a game, a benchmark, a background job), on a single Linux machine.

![The page, rendered against a fake llama-swap, GPU and models](docs/page.png)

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
  image and video models.

## Requirements

Linux with systemd user services, Python 3.11 or later (standard library only), an NVIDIA GPU with `nvidia-smi`,
llama-swap, and llama.cpp servers (or another server that answers llama.cpp's `/slots`). PyYAML is optional: the page
uses it to read context sizes and image support from the llama-swap config, and `page/perf_bench.py` needs it.

## Install and use

```sh
git clone https://github.com/emoubarak/local-inference ~/local-inference
mkdir -p ~/.config/egpu ~/.config/systemd/user ~/.local/bin
ln -s ~/local-inference/egpu ~/.local/bin/egpu
cp ~/local-inference/config/egpu.example.toml ~/.config/egpu/config.toml   # set your llama-swap model ids
cp ~/local-inference/systemd/egpu.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now egpu
```

Wrap each GPU model of llama-swap with `egpu launch SLOT --` ([example](examples/llama-swap.yaml)). Then:

```sh
egpu status                                   # who holds the card, what is wanted, free RAM
egpu run gpu --reason render -- ./render.sh   # the card for one command
id=$(egpu take ram --duration 1h); egpu release "$id"
egpu pin fast --duration 3h; egpu auto        # manual choice, then back to the default
egpu usage -- ./nightly-job.sh                # a job using the local model; yields to reservations
python3 page/server.py                        # the page on http://127.0.0.1:8435
```

Every setting is described in [docs/instance.md](docs/instance.md).

## Scope

- Owns the GPU and RAM reservations of one machine, unloading under RAM pressure, and the status page.
- Does not serve models or download them. llama-swap and llama.cpp do the serving.
- Needs Linux, systemd user services, `nvidia-smi` and llama-swap.
- Works with ComfyUI, pi, opencode and an ntfy-style notify URL if present. Without them, the catalog, plugins and alerts are absent.

## Data sources

Links checked 2026-12-24.

- GPU and its processes: local `nvidia-smi`.
- Memory, processes and locks: local `/proc`.
- Models: the local [llama-swap](https://github.com/mostlygeek/llama-swap) HTTP API.
- Services and logs: local `systemctl` and `journalctl`.
- Speeds, levels and catalog: your data files, the ComfyUI queue and model folder.
- Alerts, if `[notify] url` is set: an HTTP POST with the [ntfy](https://docs.ntfy.sh/publish/) format.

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
