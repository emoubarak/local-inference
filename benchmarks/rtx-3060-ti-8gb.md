# RTX 3060 Ti 8 GB and Radeon 780M: local LLM benchmarks (May to October 2026)

Measured on a Ryzen 7 8845HS mini PC with 64 GB of DDR5, an RTX 3060 Ti 8 GB over OCuLink and the integrated Radeon 780M.
Speeds are tokens per second. "Read" is prompt processing, "write" is generation. Method and hardware:
[README](README.md).

## Summary by model

`llama-bench` unless noted: 512 tokens read, 200 written. `-ncmoe` is the number of expert layers left on the CPU.

| Model | Size | Device | Backend | `-ncmoe` | Read | Write | Date |
|---|---:|---|---|---:|---:|---:|---|
| Qwen3-8B Q4_K_M | 4.9 GiB | RTX 3060 Ti | Vulkan | none | 2,324 | 64.3 | 2026-05 |
| Qwen3-8B Q4_K_M | 4.9 GiB | RTX 3060 Ti | Ollama (CUDA) | none | 2,318 | 71.5 | 2026-05 |
| Qwen3-8B Q4_K_M | 4.9 GiB | Radeon 780M | Vulkan | none | 272 | 15.7 | 2026-05 |
| Qwen3-8B Q4_K_M | 4.9 GiB | Radeon 780M | ROCm | none | 372 | 11.3 | 2026-05 |
| Llama-3-8B, 4 bpw | 4 bpw | RTX 3060 Ti | ExLlamaV2 0.3.2 | none | 2,900 | 73.3 | 2026-05 |
| Qwen3.6-27B Q4_K_M | 16.2 GiB | Radeon 780M | Vulkan | none | 67.7 | 4.6 | 2026-05 |
| Qwen3.6-27B Q4_K_M | 16.2 GiB | both (`-ts 3/2`) | Vulkan | none | 98.5 | 4.6 | 2026-05 |
| Gemma 4 26B-A4B UD-Q4_K_M | 15.8 GiB | RTX 3060 Ti | Vulkan | 22 | 282 | 29.0 | 2026-05 |
| Gemma 4 26B-A4B UD-Q4_K_M | 15.8 GiB | Radeon 780M | Vulkan | none | 335 | 19.0 | 2026-05 |
| Gemma 4 26B-A4B QAT UD-Q4_K_XL | not noted | RTX 3060 Ti | CUDA | 17 | 517 | 49.0 | 2026-10 |
| Qwen3.6-35B-A3B Q4_K_M | 22.3 GiB | RTX 3060 Ti | Ollama (CUDA) | auto | 71.7 | 11.2 | 2026-05 |
| Qwen3.6-35B-A3B Q4_K_M | 22.3 GiB | RTX 3060 Ti | Vulkan | 32 | 191 | 33.3 | 2026-05 |
| Qwen3.6-35B-A3B Q4_K_M | 22.3 GiB | Radeon 780M | Vulkan | none | 309 | 28.0 | 2026-05 |
| Qwen3.6-35B-A3B Q4_K_M | 22.3 GiB | both (`-ts 4/1`) | Vulkan | none | 311 | 7.3 | 2026-05 |
| Qwen3.6-35B-A3B UD-Q4_K_M | 21.1 GiB | RTX 3060 Ti | CUDA | 30 | 299 | 45.6 | 2026-10 |
| **Qwen3.6-35B-A3B UD-Q4_K_M, MTP 2** | 21.1 GiB | RTX 3060 Ti | CUDA | 33 | not noted | **58.8-59.2** | 2026-10 |

- **For a mixture of experts that does not fit, tune `-ncmoe` before anything else.** On the same card, Ollama's
  automatic split gave 11 t/s and llama.cpp with `-ncmoe 32` gave 33.
- **Splitting a model over both GPUs depends on the model.** The dense 27B read 45% faster and wrote at the same speed. The 35B
  mixture of experts read no faster than on the Radeon alone (311 against 309) and wrote about four times slower (7.3 against 28)
  with this plain layer split. Keeping only experts on the Radeon avoids that: see the last table.
- **The integrated GPU reads a 35B mixture of experts faster than the 8 GB card did in May**, because all of it fits in
  shared memory.

## Finding `-ncmoe` on 8 GB

Qwen3.6-35B-A3B, llama.cpp b11433 (Vulkan), October 6:

| `-ncmoe` | UD-Q4_K_M write | UD-IQ4_XS write |
|---:|---:|---:|
| 26 | does not load | **33.7** |
| 28 | out of memory | 32.8 |
| 29 | 33.8 | 31.9 |
| 30 | **33.8** | 31.6 |
| 32 | 31.0 | 30.7 |
| 36 | 29.8 | not measured |
| 40 | 27.3 | not measured |

Start from the lowest value that loads. From 30 to 40, each extra layer on the CPU costs about 0.6 t/s.

## Multi-token prediction (MTP)

Qwen3.6-35B-A3B, 2k of context:

| Device | Drafts | `-ncmoe` | Write | Accepted | Date |
|---|---:|---:|---:|---:|---|
| Radeon 780M (Vulkan) | none | none | 23.4 | | 2026-05 |
| Radeon 780M (Vulkan) | 2 | none | 28.2 | 73% | 2026-05 |
| Radeon 780M (Vulkan) | 3 | none | 27.2 | 60% | 2026-05 |
| RTX 3060 Ti (CUDA) | none | 30 | 45.6 | | 2026-10 |
| RTX 3060 Ti (CUDA) | 2 | 32 | 51.7-57.3 | not noted | 2026-10 |
| RTX 3060 Ti (CUDA) | 2 | 33 | **58.8-59.2** | 75% | 2026-10 |
| RTX 3060 Ti (CUDA) | 3 | 33 | 54.2-54.5 | 60% | 2026-10 |

Gemma 4 26B-A4B with its separate MTP drafter: 47.8 t/s without, 54.2 with 2 drafts, 46.6 with 3.

## Cache type

Qwen3.6-35B-A3B Q4_K_M, `-ncmoe 32`, Vulkan: f16 read 204 and write 30.1, q8_0 read 200 and write 30.7, q4_0 read 196 and write
29.9. q8_0 halves the cache for free.

## ROCm vs Vulkan on the Radeon 780M

Qwen3-8B Q4_K_M:

| Backend | Flash attention | Read | Write |
|---|---|---:|---:|
| Vulkan | off | 261 | 15.6 |
| **Vulkan** | on | 273 | **15.8** |
| ROCm | off | 341 | 11.0 |
| **ROCm** | on | **372** | 11.3 |

ROCm for reading long documents, Vulkan for chatting.

## Qwen3.8-27B in 2 bits

| File | Device | Write | Read (8k prompt) | Date |
|---|---|---:|---:|---|
| UD-IQ2_XXS, fully on the card | RTX 3060 Ti | 27 | 596-644 | 2026-10-12 |
| Saluki 2-bit mix, output head on the CPU | RTX 3060 Ti | 20 | 577 | 2026-10-12 |
| ISTA IQ2_XS, MTP 2 | Radeon 780M | 10.1 | 94 | 2026-10-10 |
| Saluki 2-bit mix, MTP 2 | Radeon 780M | 8.9-11.3 | 102 | 2026-10-10 |
| Saluki, 54 layers on the card, rest on the CPU | RTX 3060 Ti | 1.4-2.3 | 21 | 2026-10-10 |

A dense model that spills out of VRAM collapses. A mixture of experts does not.

## Qwen3.8-Flash-Next 180B with Strata

Q2_0 weights (66 GB) on an 8 GB card. Full config and raw runs:
[strata-flash-next-egpu](https://github.com/mahdidaemon/strata-flash-next-egpu/blob/main/rtx-3060-ti-8gb/README.md).

| Step | Date | Write (poem) | Read (7.9k prompt) |
|---|---|---:|---:|
| Strata 0.1.41, default setup | 10-09 | 21-28 | 27 |
| 0.1.41 + `STRATA_PREFILL_CPU_SHARE=1` | 10-09 | 19-23 | 85 |
| 0.1.43, calibrated + CPU share | 10-12 | 37-55 | 85 |
| **same config, OCuLink at Gen4 x4** | 10-13 | **52-62** | **396** |
| same, context raised from 32k to 64k | 10-13 | 52-55 | 391 |
| 0.1.44.1, calibrated | 10-14 | 50-56 | 391 |
| Radeon 780M alone, 0.1.41 | 10-10 | 10.3 | 84 |
| Radeon 780M alone, 0.1.44.1 | 10-15 | 15.0-15.3 | crashed the machine |

`STRATA_PREFILL_CPU_SHARE=1` lets the CPU compute the experts that are not on the card while a prompt is read. On 8 GB it
tripled the read speed.

## What a bad OCuLink link costs

The first cable produced errors at Gen4, so the link was forced down to Gen3 for a few days, and measured far under what
Gen3 x4 allows. A new cable on October 13 brought it back to Gen4 x4:

| Measure | Degraded link | Gen4 x4 |
|---|---:|---:|
| Copy, host to card | 1.13 GB/s | 6.68 GB/s |
| Strata, prompt read | 85 | 396 |
| Strata, writing | 37-55 | 52-62 |
| Qwen3.6-35B-A3B, prompt read | 444-458 | 876 |
| Qwen3.6-35B-A3B, writing | 39-43 | 45.1 |

Reading prompts depends on the link; writing much less. If prompt processing looks slow on an eGPU, measure the link
first (`nvidia-smi --query-gpu=pcie.link.gen.current,pcie.link.width.current --format=csv`, under load).

The Qwen3.6 rows use both GPUs: attention and 6 to 7 expert layers on the RTX, the other experts on the Radeon.

## Small quality checks

- MATH level 5, first 20 problems, no reasoning, answers checked by hand: Qwen3.8-Flash-Next Q2_0 16/20, Qwen3.6-35B-A3B Q4
  13/20.
- HumanEval, first 40 problems: Qwen3.8-Flash-Next 39/40, Qwen3.6-35B-A3B 40/40.

Small samples: they show that the 2-bit 180B is not broken, not that it is better.
