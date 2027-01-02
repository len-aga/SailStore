"""Official F-Droid repository. Use only a verified v2 index."""
import hashlib
import unicodedata
import html
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from urllib.parse import quote

import catalog
import preferences

BASE = "https://f-droid.org/repo"
CACHE = Path.home()/".cache/io.github.len_aga/SailStore"
INDEX = CACHE/"fdroid.json"
SOURCES = preferences.ROOT/"fdroid-apps.json"


def record(pkg, repo=True):
    if not catalog.PACKAGE.fullmatch(pkg):
        return False
    data = preferences.read(SOURCES)
    data[pkg] = bool(repo)
    preferences.write(SOURCES, data)
    return True


def fetch(name, target, limit):
    subprocess.run(["curl","-q","-fsSL","--proto","=https","--max-time","180",
                    "--max-filesize",str(limit),"--compressed",*preferences.interface(),
                    "-o",str(target),BASE+name], check=True, timeout=190)


def localize(values, german):
    if not values:
        return ""
    return ((values.get("de") or values.get("de-DE")) if german else None) or values.get("en-US") or values.get("en") or next(iter(values.values()))


def compact(data, sdk):
    entries = {}
    for pkg, app in data["packages"].items():
        if not catalog.PACKAGE.fullmatch(pkg):
            continue
        meta = app["metadata"]
        for v in app["versions"].values():
            m = v["manifest"]
            f = v["file"]
            minimum = m.get("usesSdk",{}).get("minSdkVersion",1)
            if (v.get("releaseChannels") or minimum>sdk or
                    (m.get("nativecode") and "arm64-v8a" not in m["nativecode"]) or
                    not re.fullmatch(r"/[A-Za-z0-9._+-]+\.apk",f["name"]) or
                    m["versionCode"]<=entries.get(pkg,{}).get("number",0)):
                continue
            row = dict(added=meta.get("added",0),updated=meta.get("lastUpdated",0),number=m["versionCode"], version=m.get("versionName") or str(m["versionCode"]),
                       min=minimum, file={k:f[k] for k in ("name","size","sha256")})
            for key in ("name","summary","description","icon"):
                row[key] = [localize(meta.get(key), lang) for lang in (False,True)]
            entries[pkg] = row
    return entries


def refresh():
    import transfer
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        jar, entry, raw = (Path(tmp)/s for s in ("entry.jar","entry.json","index.json"))
        fetch("/entry.jar",jar,1000000)
        subprocess.run([transfer.JAVA,"-Xmx64m","-cp",str(transfer.BRIDGE/"play.jar")+":"+str(transfer.BRIDGE/"lib/*"),
                        "PlayKt","--verify-fdroid",str(jar),str(entry)], check=True, timeout=30)
        signed = json.loads(entry.read_text(encoding="utf-8"))
        info = signed["index"]
        stamp = signed["timestamp"]/1000
        if not time.time()-30*86400 < stamp < time.time()+86400 or info["size"]>180000000:
            raise ValueError("index")
        fetch("/index-v2.json",raw,180000000)
        with raw.open("rb") as stream:
            if raw.stat().st_size != info["size"] or hashlib.file_digest(stream,"sha256").hexdigest()!=info["sha256"]:
                raise ValueError("integrity")
        rows = compact(json.loads(raw.read_bytes()), int(catalog.local()["sdk"]))
        if not rows:
            raise ValueError("empty")
        output = Path(tmp)/"filtered.json"
        output.write_text(json.dumps(dict(stamp=stamp, apps=rows),ensure_ascii=False),encoding="utf-8")
        output.chmod(0o600)
        output.replace(INDEX)
        return rows


def apps():
    if not preferences.get()["fdroid"]:
        raise ValueError("disabled")
    cached = preferences.read(INDEX)
    if not cached or "added" not in next(iter(cached["apps"].values()), {}) or time.time()-INDEX.stat().st_mtime>86400 or time.time()-cached["stamp"]>30*86400:
        return refresh()
    return cached["apps"]


def row(pkg, data, german):
    i = int(german)
    icon = data["icon"][i]
    return dict(pkg=pkg, title=data["name"][i] or pkg, info="F-Droid · "+data["version"],
                icon=BASE+quote(icon["name"]) if icon and icon["name"].startswith("/") else "",
                description=html.unescape(re.sub("<[^>]+>","",data["description"][i] or data["summary"][i])),
                min=data["min"], source="fdroid")


def normalized(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in text if not unicodedata.combining(c))))


def search(query, german):
    try:
        q = normalized(query)
        if not q:
            return dict(rows=[], total=0, error=False)
        terms = q.split()
        compact = q.replace(" ","")
        index = apps()
        matches = []
        for pkg, data in index.items():
            name = normalized(data["name"][int(german)] or pkg)
            text = normalized(" ".join([pkg]+data["name"]+data["summary"]))
            if all(word in text for word in terms) or compact in name.replace(" ",""):
                matches.append((name.replace(" ","") != compact,not name.startswith(q),name,pkg))
        matches.sort()
        rows = []
        for *_, pkg in matches[:60]:
            item = row(pkg,index[pkg],german)
            item.pop("description",None)
            rows.append(item)
        return dict(rows=rows,total=len(matches),error=False)
    except Exception as exc:
        return dict(rows=[],error=True,wifi=str(exc)=="wifi")


def details(pkg, german):
    try:
        return row(pkg,apps()[pkg],german)
    except Exception:
        return {}


def offer(pkg):
    data = apps()[pkg]
    f = data["file"]
    return dict(version=data["version"],code=str(data["number"]),
                files=[dict(f,type="BASE",url=BASE+f["name"])])


def metric(server, name):
    url = "https://fdroid.gitlab.io/metrics/http%02d.fdroid.net/" % server + name
    raw = subprocess.check_output(["curl","-q","-fsSL","--proto","=https","--max-time","10",
                                   "--max-filesize","5000000",*preferences.interface(),url],timeout=12)
    return json.loads(raw)


def hits(paths):
    counts = {}
    for path, stats in paths.items():
        match = re.fullmatch(r"/repo/(.+)_[0-9]+\.apk",path)
        if match and catalog.PACKAGE.fullmatch(match[1]):
            pkg = match[1]
            counts[pkg] = counts.get(pkg,0)+int(stats["hits"])
    return counts


def ranking():
    cache = CACHE/"weekly.json"
    if cache.exists() and time.time()-cache.stat().st_mtime<86400:
        return preferences.read(cache)
    totals = {}
    week = ""
    for server in (2,3,4):
        try:
            if not week:
                week = max(n for n in metric(server,"index.json") if re.fullmatch(r"\d{4}-\d\d-\d\d\.json",n))
            for pkg, count in hits(metric(server,week)["paths"]).items():
                totals[pkg] = totals.get(pkg,0)+count
        except (OSError,ValueError,KeyError,subprocess.SubprocessError):
            continue
    if not totals:
        raise ValueError("metrics")
    result = dict(week=week[:10],counts=totals)
    preferences.write(cache,result)
    return result


def discover(kind, german):
    try:
        index = apps()
        if kind == "charts":
            report = ranking()
            scores = report["counts"]
            label = ("APK-Abrufe · Woche ab " if german else "APK requests · Week of ")+report["week"]
        else:
            scores = {pkg:entry[kind] for pkg,entry in index.items() if entry[kind]}
            label = ""
        result = []
        for pkg in sorted(index.keys() & scores.keys(),key=lambda p:(-scores[p],p))[:50]:
            item = row(pkg,index[pkg],german)
            when = time.strftime("%d.%m.%Y" if german else "%Y-%m-%d",time.gmtime(scores[pkg]/1000))
            item["info"] = (str(scores[pkg]) if kind=="charts" else when)+" · "+index[pkg]["version"]
            item.pop("description",None)
            result.append(item)
        return dict(rows=result,error=False,label=label)
    except Exception as exc:
        return dict(rows=[],error=True,wifi=str(exc)=="wifi")
