# Local LLM benchmarks: RTX 3080 20 GB, RTX 3060 Ti 8 GB and Radeon 780M

Language model speed tests run on one mini PC between May and December 2026: llama.cpp (CUDA, Vulkan, ROCm), Strata,
NInfer, llamAmpere, maya-ik2, ExLlama and a few others, including the ones that lost. For anyone with an 8 GB or 20 GB
NVIDIA card, 64 GB of RAM and a mixture-of-experts model that does not fit in VRAM.

| Page | What is in it |
|---|---|
| [RTX 3080 20 GB](rtx-3080-20gb.md) | October 28 to December 29, 2026: Qwen4-35B-A3B, Muse Glimmer 1.5 30B, Mistral 5 Nano 95B, Qwen3.8-Flash-Next 180B, Inkling 2 Mini, Qwen3.8-27B, DeepSeek V4.1 Flash, Qwen3.6-35B-A3B |
| [RTX 3060 Ti 8 GB and Radeon 780M](rtx-3060-ti-8gb.md) | May to October 2026: Qwen3.6-35B-A3B, Qwen3.6-27B, Gemma 4 26B-A4B, Qwen3-8B, Qwen3.8-27B in 2 bits, Qwen3.8-Flash-Next 180B, expert offload and OCuLink link speed |
| [daily-models.csv](daily-models.csv) | The 37 automatic runs of the models in daily use, one line per run |
| [strata-flash-next-egpu](https://github.com/mahdidaemon/strata-flash-next-egpu) | Full configs, scripts and raw runs for Qwen3.8-Flash-Next 180B on both cards |

## Last run of each model on the RTX 3080 20 GB

Tokens per second, two passes each. Same prompts for every model. "Agent" is the total time of 11 requests that grow a
conversation from about 26k to 30k tokens; "40 products" is 40 two-digit multiplications without reasoning.

| Model (weights) | Engine | Date | Prose | Code | Short JSON | Prompt read | Agent | 40 products | VRAM / RAM |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B (IQ3_XXS, 15.1 GB) | Strata engine 0.1.94 | 2026-12-27 | 197-202 | 284-294 | 259-276 | 5,188 | 9.6 s | 40 | 15.6 / 18.4 GB |
| Muse Glimmer 1.5 30B (UD-Q4_K_XL, 15.7 GB) | llamAmpere v0.9.3.2 | 2026-12-27 | 78-83 | 143-166 | 107-112 | 1,083 | 38.7 s | 40 | 19.5 / 9.6 GB |
| Mistral 5 Nano 95B (Compact, 38.2 GB) | Strata engine 0.1.96 | 2026-12-29 | 89-90 | 66-69 | 74-89 | 2,747 | 46.6 s | 40 | 19.5 / 29.6 GB |
| Inkling 2 Mini (UD-Q4_K_XL, 17.6 GB) | maya-ik2 262540e | 2026-12-03 | 111-114 | 112-113 | 116-117 | 2,279 | 19.8 s | 31 | 19.3 / 2.2 GB |
| Qwen3.8-Flash-Next 180B (Q2_0, 66.4 GB) | Strata 0.2.19 | 2026-12-03 | 79-114 | 144-167 | 79-84 | 2,113 | 24.8 s | 40 | 18.7 / 40.2 GB |
| Qwen3.8-27B (IQ4_XS, 15.6 GB) | llamAmpere v0.6.4 | 2026-11-28 | 55-56 | 81 | 100-103 | 1,299 | 31.6 s | 39 | 19.1 / 4.1 GB |

What these numbers say on this machine:

- **Fastest: Qwen4-35B-A3B.** About 200 t/s in prose, 290 in code, and a 24k prompt read in 4.6 s.
- **64 GB of RAM and a 20 GB card are enough for a 180B model** at 79-167 t/s, when the engine keeps the hot experts on the
  card. The price is 40 GB of host memory.
- **The engine matters as much as the card.** Mistral 5 Nano went from 39-40 t/s to 68-70 t/s in prose, and its prompt read
  from 309 to 1,597 t/s, in one day by changing the engine. The card did not change.

## Timeline

| Date | Card | What changed |
|---|---|---|
| 2026-05 | RTX 3060 Ti 8 GB + Radeon 780M | First llama.cpp series: Qwen3-8B, Qwen3.6-27B, Qwen3.6-35B-A3B, Gemma 4 26B-A4B |
| 2026-10-06 | RTX 3060 Ti | CUDA build, multi-token prediction (MTP): Qwen3.6-35B-A3B at 59 t/s |
| 2026-10-09 | RTX 3060 Ti | First Strata run of Qwen3.8-Flash-Next 180B: 19-23 t/s over a degraded link |
| 2026-10-13 | RTX 3060 Ti | New OCuLink cable, Gen4 x4: prompt read from 85 to 396 t/s |
| 2026-10-28 | RTX 3080 20 GB | New card. Qwen3.6-35B-A3B from 45.6 to 142 t/s |
| 2026-11-18 | RTX 3080 | Qwen3.8-27B under llamAmpere, adaptive MTP |
| 2026-11-22 | RTX 3080 | Strata 0.2.19: agent session from 44 s to 27 s |
| 2026-11-23 | RTX 3080 | Inkling 2 Mini under maya-ik2 |
| 2026-12-04 | RTX 3080 | Qwen4-35B-A3B under Strata: 170-230 t/s |
| 2026-12-17 | RTX 3080 | Mistral 5 Nano 95B: llama.cpp, then Strata, then NInfer |
| 2026-12-19 | RTX 3080 | Muse Glimmer 1.5 30B with DFlash2 drafts |
| 2026-12-26 | RTX 3080 | Muse at 262k of context, Mistral 5 Nano back on Strata (agent session from 75 s to 36 s) |

## Hardware

| Part | Detail |
|---|---|
| PC | Minisforum mini PC, Ryzen 7 8845HS (8 cores, AVX-512), 64 GB DDR5, Fedora 44 |
| eGPU until 2026-10-28 | RTX 3060 Ti 8 GB |
| eGPU since 2026-10-28 | RTX 3080 20 GB (memory-modded), 320 W limit, 721-725 GB/s of VRAM read bandwidth measured |
| Link | OCuLink, PCIe Gen4 x4: 6.66 GB/s host to card, 6.58 GB/s card to host |
| iGPU | Radeon 780M (gfx1103), shares the system memory |

## How the daily models are measured

- Each run starts the model from its real serving config, alone on the card, and repeats the same bench: a 20-line poem
  (600 tokens), a Python class with tests (800 tokens), a short JSON answer (200 tokens), a fresh 21k to 24k token prompt,
  an 11-request agent session and 40 multiplications. Reasoning off. The prompts are in French.
- Speeds are seen by the client over HTTP, so they sit slightly under what an engine prints in its own log.
- A nightly job measures a model again when its config, weights or engine changed. That is why some models have ten
  runs and others one.
- [`page/perf_bench.py`](../page/perf_bench.py) in this repository runs the same kind of test, with English prompts, on any
  model served by llama-swap.

## Limits

- Not a complete log: small variations that changed nothing are left out, and so are image, audio and video models.
- One machine. Expect other numbers with another CPU, link or memory speed, above all when experts stay in RAM.
- Most comparisons have two passes per setting. Treat gaps under 5% as noise.
- Runs from different months use different prompts and engine versions. Compare inside a table, not across pages.
- Several weights are community variants with refusals removed. The exact file name is in the CSV.
- Speeds are not quality. The few quality checks here are small (40 products, a 40-point web agent exam).
