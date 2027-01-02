"""Explicit Play checks and a single, serial AppSupport installation queue."""
import json
import re
import time
from pathlib import Path

import fdroid
import preferences
import catalog
import transfer

CONFIG = Path.home()/".config/io.github.len_aga/SailStore/updates.json"
rows = {}
queue = []
phase = "idle"
current = ""
deadline = 0
german = False
completed = failed = total = 0


def compare(local, remote):
    if not local or not remote:
        return "unknown"
    if local == remote:
        return "current"
    values = []
    for value in (local, remote):
        if not re.fullmatch(r"[vV]?[0-9]{1,18}(?:\.[0-9]{1,18})*", value):
            return "unknown"
        parts = list(map(int, value.lstrip("vV").split(".")))
        while parts and not parts[-1]:
            parts.pop()
        values.append(parts)
    return "available" if values[1] > values[0] else "current"


def exclusions():
    try:
        data = json.loads(CONFIG.read_text())
        if not isinstance(data, list) or not all(isinstance(p, str) for p in data):
            raise ValueError("Invalid exclusion list")
        return set(data)
    except FileNotFoundError:
        return set()


def exclude(pkg, value):
    if phase != "idle" or pkg not in rows:
        raise ValueError("Invalid selection")
    blocked = exclusions()
    (blocked.add if value else blocked.discard)(pkg)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    temp = CONFIG.with_suffix(".tmp")
    temp.write_text(json.dumps(sorted(blocked)))
    temp.replace(CONFIG)
    rows[pkg].update(status="excluded" if value else "unchecked", remote="", code="")
    return snapshot()


def snapshot():
    ordered = sorted(rows.values(), key=lambda r: (r["status"] == "excluded",
                     r["status"] != "available", r["title"].casefold()))
    return dict(rows=ordered, count=sum(r["status"] == "available" for r in ordered))


def scan(check, language):
    global rows
    if phase != "idle":
        raise ValueError("Busy")
    local = catalog.local()
    if local["error"]:
        raise ValueError("AppSupport")
    blocked = exclusions()
    rows = {}
    packages = []
    known = preferences.read(fdroid.SOURCES)
    repo = None
    for row in local["rows"]:
        pkg = row["pkg"]
        if row.get("source") in ("system", "microg") or pkg in (catalog.HELPER, "android", "com.google.android.gms", "com.android.vending") or pkg.startswith("com.android."):
            continue
        rows[pkg] = dict(row, remote="", code="", status="excluded" if pkg in blocked else "unchecked")
        if pkg not in blocked and check:
            if not known.get(pkg):
                packages.append(pkg)
                continue
            if not preferences.get()["fdroid"]:
                rows[pkg]["status"] = "disabled"
                continue
            try:
                if repo is None:
                    repo = fdroid.apps()
                item = repo.get(pkg)
                if item:
                    rows[pkg].update(repo=True,remote=item["version"],code=str(item["number"]),
                                     status=compare(row["info"],item["version"]))
                else:
                    rows[pkg]["status"] = "missing"
            except Exception:
                repo = {}
                rows[pkg]["status"] = "network"
    for i in range(0, len(packages), 40):
        group = packages[i:i+40]
        try:
            offers = transfer.resolve("--updates", language, group)
        except (ValueError, OSError, StopIteration):
            for pkg in group:
                rows[pkg]["status"] = "network"
            continue
        for pkg in group:
            rows[pkg]["status"] = "missing"
        for offer in offers:
            pkg = offer["pkg"]
            if pkg in group:
                row = rows[pkg]
                row.update(remote=offer["version"], code=offer["code"],
                           status=compare(row["info"], offer["version"]) if offer["eligible"] else "unsupported")
    return snapshot()


def start(pkg, language):
    global phase, queue, german, completed, failed, total
    if phase != "idle":
        raise ValueError("Busy")
    blocked = exclusions()
    queue = [p for p, r in rows.items() if (not pkg or p == pkg)
             and r["status"] == "available" and p not in blocked]
    completed = failed = 0
    total = len(queue)
    german = language
    phase = "next"
    return poll(True)


def finish(result):
    global phase, current, completed, failed
    row = rows[current]
    if result == "success":
        row.update(info=row["remote"], status="updated")
        completed += 1
    else:
        row["status"] = result
        failed += 1
        if result in ("cancelled", "permission", "helper", "timeout", "space", "wifi"):
            queue.clear()
    transfer.discard()
    current = ""
    phase = "next"


def unchanged():
    return any(r["pkg"] == current and r["info"] == rows[current]["info"]
               for r in catalog.local()["rows"])


def poll(active, stop=False):
    global phase, current, deadline
    if stop:
        queue.clear()
        if phase == "download":
            transfer.cancel()
            phase = "stopping"
    if phase == "next" and queue and active:
        current = queue.pop(0)
        row = rows[current]
        begin = transfer.from_fdroid if row.get("repo") else transfer.start
        if not unchanged() or not begin(current, german, (row["code"], row["remote"])):
            finish("changed")
        else:
            phase = "download"
    elif phase in ("download", "stopping"):
        stage = transfer.state()["stage"]
        if stage == "ready" and phase == "download":
            if active:
                phase = "launch"
        elif stage not in ("resolving", "loading"):
            finish("cancelled" if phase == "stopping" else stage)
    elif phase == "launch" and (active or stop):
        result = "cancelled" if stop else transfer.android_install(current) if unchanged() else "changed"
        if result == "requested":
            phase = "confirm"
            deadline = time.monotonic() + 300
        else:
            finish(result)
    elif phase == "confirm":
        result = transfer.status()
        if result or time.monotonic() > deadline:
            finish(result or "timeout")
    if phase == "next" and not queue:
        phase = "idle"
    state = transfer.state()
    return dict(phase=phase, title=rows[current]["title"] if current else "",
                progress=state.get("done", 0)/max(1, state.get("total", 0)),
                completed=completed, failed=failed, total=total,
                **(snapshot() if phase == "idle" else {}))
