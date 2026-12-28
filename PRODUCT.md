# Product: Local inference

## Surface & Mode
- Platform: web (desktop 1440, mobile 390 / touch 448, iframe in the hub)
- Mode: Operate (status page: what runs on the GPU, RAM and processor, and control it)

## Users & Job
- Primary user: a solo developer sharing one NVIDIA GPU and host RAM between local LLMs (llama-swap), image/video tools and ordinary jobs on one Linux PC.
- Core job: see at a glance what holds the card, the iGPU and the processor, then load, unload, start, stop or read logs without touching a terminal.
- Day-1 experience: hardware boxes show the card, RAM+iGPU and processor (free or used), an empty services list and no models yet, each with a calm one-line explanation; nothing looks broken at zero.

## Mental Model (<= 4 objects)
1. Hardware (diagram): what is loaded on the GPU, iGPU and CPU right now, who started it, and the live use of each part. Clicking a part opens full measurements and its load/unload actions; clicking a running item opens its model sheet.
2. Services: the systemd units behind local inference (model server, arbiter, nightly timer, relay, ComfyUI, transcription, dictation) grouped by state; start, stop, restart, boot toggle, logs.
3. Models: installed chat, image, video, audio, voice and embedding models; each opens a sheet with context, level, measured speed, parallel chats and Load/Unload. Benchmarks opens the measured tables.

## Real Volume & Constraints (measured 2026-12-28 on the live instance)
- 7 services (1 stopped), 10 declared llama models (2 loaded: 1 GPU chat model, 1 iGPU embedding), 32 installed models in 8 categories, 19 levels, 7 measured models, 4 diagram nodes, 7 perf document sections.
- Preserved capabilities: every action, endpoint, keyboard path and dialog of v1 stays reachable; zero build step, Python stdlib server only.
- Cut or folded from primary view: long model names and descriptions stay in title / detail sheet, the arbiter block and automatic aliases sit under "Load by hand", benchmark tables sit in the Benchmarks dialog tabs, per-process measurements sit in the hardware dialog.

## Surfaces
- Standalone page and iframe embedded in the hub (`in-hub`: hub owns the frame and theme; only the title and theme picker are hidden).
- Touch: 44 px targets, bottom sheet for row menus; keyboard: Tab order follows reading order, Enter/Space opens pickers and rows, Escape closes menus and dialogs, arrows move in pickers, segmented control and benchmark tabs.
