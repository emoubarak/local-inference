---
name: egpu
description: Share one NVIDIA GPU and the host RAM between local LLMs served by llama-swap and other programs, with the egpu command. Use before running anything that needs the card (render, training, image or audio model), to see who holds it, to load another local model, or to install and check the arbiter.
license: MIT
---

# egpu

`egpu --help` is the reference. All settings: `docs/instance.md`.

| Need | Command |
|---|---|
| Who holds the card, free RAM | `egpu status`, `egpu status --json` |
| The card for one command | `egpu run gpu --reason "..." -- command` (RAM only: `egpu run ram`) |
| The card across several commands | `id=$(egpu take gpu --duration 1h)`, then `egpu release "$id"` |
| Another local model | `egpu pin SLOT --duration 3h`, back with `egpu auto` |
| A background job using the local model | `egpu usage -- command` |
| Check the installation | `egpu doctor --json`, `egpu config` |
| Install config and units | `egpu install`, add `--enable` to start them |

Exit 75 means the card is taken or the wait was too long: say so, do not bypass it. Release what you took.
