# Configuring an instance

The engine holds no machine-specific values. An instance is a config file (`~/.config/egpu/config.toml`, or
`$EGPU_CONFIG`), plus systemd units and llama-swap config that point at your clone. Keep secrets in a separate env file.
[config/egpu.example.toml](../config/egpu.example.toml) is a starting point.

## Sections

| Section | Keys |
|---|---|
| top level | `default`: the slot loaded when the card is free (else the first one) |
| `[llama_swap]` | `url`, `unit` |
| `[gpu]` | `nvidia_smi`, `name_match`, `cuda_marker`, `other_device_marker`, `boot_wait_s` |
| `[slots.NAME]` | `model`, `label`, `min_ram_gb`, `resume_ram_gb`, `pressure_gb`, `psi_grace_s`, `heavy`, `keep_free_gb`, `reclaim_on_demand`, `count_gpu_active` |
| `[aliases]` | old or short slot name = slot name |
| `[thresholds]` | `critical_gb`, `psi_full_pct`, `psi_ceiling_gb`, `pressure_s`, `reclaim_max_gb`, `reclaim_every_s`, `lease_quiet_s`, `preempt_s`, `rest_s`, `gone_grace_s`, `step_s` |
| `[reclaim]` | `exclude`: regex of cgroups never swapped out |
| `[kill]` | `patterns`: regexes of model processes to kill at the RAM floor, matched on "argv0 basename + arguments". Default: what llama-swap started on the card |
| `[sessions]` | `process_names`: parent processes that own a reservation (`release` without id) |
| `[paths]` | `run`, `state`, `pin`, `meminfo`, `psi`, `cgroup`, `systemctl`, `systemd_run`, `journalctl`, `unit` |
| `[notify]` | `url` (ntfy-style POST, `${VAR}` read from `env_file`), `env_file`, `host_name`, `boot_report_after_s`. Off without `url` |
| `[[guarded_agents]]`, `[agent_guard]` | Agents (running on the local model) that may not run, take, pin or auto. `name`, `match` (substring of the command line), `comm` (exact process name); `exempt`, `may_use_remote_models`, `remote_model_regex` |
| `[[borrow]]` | Exception to the guard for `run`: `command_regex`, and for a temporary script `script_contains`, `script_excludes` |
| `[compat.commands]`, `[compat.options]` | Other names for commands and options, for existing scripts |
| `[compat.json_keys]` | Extra key names added to `status --json` |
| `[compat.python]` | Extra function names for scripts that import `egpu` |

Most values also have an environment override (`EGPU_SWAP`, `EGPU_RUN`, `EGPU_MEMINFO`, `EGPU_NVSMI`, ...); see the
top of `egpu`.

## Status page

`EGPU_PAGE_HOST` (127.0.0.1), `EGPU_PAGE_PORT` (8435), `EGPU_PAGE_HOSTS` (extra accepted Host names, comma separated),
`EGPU_BIN` (path of `egpu`).

## Python clients

`egpu` can be imported by path. The stable names are `available()`, `wait_available(seconds)`, `mark_busy()`,
`refuse_local_agent(what)` and `rundir()`; a client holds a shared `flock` on `rundir()/usage.lock` while it uses the
model.
