"""systemd --user (or system) units: state, start and stop, journal. The browser only ever names a configured item."""
import subprocess

PROPS = ("ActiveState,SubState,UnitFileState,ActiveEnterTimestamp,MemoryCurrent,NextElapseUSecRealtime,"
         "LastTriggerUSec,Result,LoadState")


def run(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"{cmd[0]} is not responding (timed out after {timeout} s)"
    except OSError as e:
        return 127, f"{cmd[0]}: {e}"
    return p.returncode, (p.stdout + p.stderr).strip()


def sysctl(scope):
    return ["systemctl", "--user"] if scope == "user" else ["systemctl", "--no-ask-password"]


def unit_state(scope, unit):
    _, out = run(sysctl(scope) + ["show", unit, "-p", PROPS])
    s = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    mem = s.get("MemoryCurrent", "")
    return {
        "active": s.get("ActiveState"), "sub": s.get("SubState"), "boot": s.get("UnitFileState"),
        "since": s.get("ActiveEnterTimestamp") or None, "result": s.get("Result"),
        "memory": int(mem) if mem.isdigit() else None, "next": s.get("NextElapseUSecRealtime") or None,
        "last": s.get("LastTriggerUSec") or None, "loaded": s.get("LoadState"),
    }


def job_failed(scope, unit):
    """A timer is fine while the job it runs has failed: report the job too."""
    return unit.endswith(".timer") and unit_state(scope, unit[:-len(".timer")] + ".service")["active"] == "failed"


def act(item, action):
    if item.get("readonly"):
        return 403, "This service is read-only here."
    scope, unit = item["scope"], item["unit"]
    if action in ("start", "stop", "restart"):
        return run(sysctl(scope) + [action, unit], 120)
    if action in ("enable", "disable"):
        if item.get("noboot"):
            return 400, "Startup is managed elsewhere, it cannot be changed here."
        return run(sysctl(scope) + [action, unit])
    return 400, "Unknown action."


def logs(item):
    if item.get("private"):
        return "Private log: this page does not read it."
    cmd = ["journalctl", "--no-pager", "-n", "150", "-o", "short-iso"]
    cmd += ["--user-unit", item["unit"]] if item["scope"] == "user" else ["-u", item["unit"]]
    return "\n".join(line for line in run(cmd)[1].splitlines()
                     if not (line.startswith("Journal file ") and line.endswith("is truncated, ignoring file.")))
