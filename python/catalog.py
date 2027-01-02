import html
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+")
ROOT = "https://play.google.com/store/"


def command(*args):
    return subprocess.run(args, capture_output=True, timeout=12, check=True,
                          text=True, errors="replace").stdout


def local():
    release = {}
    try:
        for line in Path("/opt/appsupport/build.prop").read_text().splitlines():
            key, _, value = line.partition("=")
            if key in ("ro.build.version.release", "ro.build.version.sdk"):
                release[key] = value
    except OSError:
        pass
    result = dict(android=release.get("ro.build.version.release", "?"),
                  sdk=release.get("ro.build.version.sdk", "?"), rows=[], error=False)
    try:
        entries = {}
        microg = set()
        for line in command("/usr/bin/appsupport-pm", "listFull").splitlines():
            parts = line.split(";")
            if len(parts) >= 4 and PACKAGE.fullmatch(parts[0]):
                if parts[1].startswith("org.microg."):
                    microg.add(parts[0])
                entries[parts[0]] = dict(pkg=parts[0], title=parts[2] or parts[0],
                                         info=parts[3], icon=local_icon(parts))
        import preferences
        known = preferences.read(preferences.ROOT/"fdroid-apps.json")
        for pkg in entries.keys() & known.keys():
            entries[pkg]["source"] = "fdroid" if known[pkg] else "play"
        for pkg, item in entries.items():
            if pkg in microg:
                item["source"] = "microg"
            elif pkg.startswith("com.android."):
                item["source"] = "system"
        result["rows"] = sorted(entries.values(), key=lambda row: row["title"].casefold())
    except (OSError, subprocess.SubprocessError):
        result["error"] = True
    return result


def fetch(page, params, german):
    url = ROOT + page + "?" + urlencode(dict(params, hl="de" if german else "en",
                                            gl="DE" if german else "US"))
    with urlopen(url, timeout=12) as response:
        if not response.geturl().startswith(ROOT):
            raise ValueError("redirect")
        return response.read(6000000).decode("utf-8", "replace")


def icon(url):
    return url if url.startswith("https://play-lh.googleusercontent.com/") else ""


def parse_search(source):
    rows = {}
    for match in re.finditer(r'<a\b[^>]*?href="/store/apps/details\?id=([^"&]+)[^"]*"[^>]*>', source):
        pkg = match[1]
        if pkg in rows or not PACKAGE.fullmatch(pkg):
            continue
        chunk = source[match.end():match.end()+12000].split("<a ", 1)[0].split("</a>", 1)
        card = chunk[0] or (chunk[1] if len(chunk)>1 else "")
        title = re.search(r'aria-label="([^"]+)"', match[0]) or re.search(r'<span[^>]*>([^<]+)</span>', card)
        title = title or re.search(r'<div title="([^"]+)"', card)
        author = re.search(r'class="(?:wMUdtb|LbQbAe)">([^<]+)<', card)
        image = re.search(r'<img src="([^"]+=s\d+)"', card)
        rows[pkg] = dict(pkg=pkg, title=html.unescape(title[1]) if title else pkg,
                         info=html.unescape(author[1]) if author else "",
                         icon=icon(image[1]) if image else "")
        if len(rows) == 40:
            break
    return list(rows.values())


def search(query, german):
    try:
        source = fetch("search", dict(q=query.strip()[:120], c="apps"), german)
        rows = parse_search(source)
        return dict(rows=rows, error=not rows and "/store/apps/details?id=" in source)
    except (OSError, ValueError):
        return dict(rows=[], error=True)


def details(pkg, german):
    if not PACKAGE.fullmatch(pkg):
        return {}
    try:
        source = fetch("apps/details", dict(id=pkg), german)
        for block in re.findall(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', source, re.S):
            data = json.loads(block)
            if data.get("operatingSystem") == "ANDROID":
                return dict(title=data["name"], info=data.get("author", {}).get("name",""),
                            icon=icon(data.get("image","")), description=html.unescape(data.get("description","")),
                            rating=str(data.get("aggregateRating", {}).get("ratingValue",""))[:4])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return {}


def activity(pkg):
    if not PACKAGE.fullmatch(pkg):
        return ""
    for line in command("/usr/bin/appsupport-pm", "listFull").splitlines():
        fields = line.split(";")
        if len(fields)>=4 and fields[0]==pkg and re.fullmatch(r"[A-Za-z0-9_.$]+",fields[1]):
            return fields[1]
    return ""


def launch(pkg):
    try:
        component = activity(pkg)
        if component:
            command("/usr/bin/apkd-launcher",pkg+".apk",pkg+"/"+component)
            return True
    except (OSError,subprocess.SubprocessError):
        pass
    return False


HELPER = "org.lenaga.sailstore.removal"
COMPONENT = HELPER+"/"+HELPER+".RemovalActivity"


def helper_status():
    # The backup activity was introduced in helper 0.3. Query only, never launch.
    try:
        output = command("/usr/bin/apkd-launcher", "-q", "-a", "android.intent.action.VIEW",
                         "-d", "sailstore-backup:test")
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    component = HELPER + "/" + HELPER + ".BackupActivity"
    for line in output.splitlines():
        if component in line:
            version = re.search(r"\bv([0-9]+(?:\.[0-9]+)+)\b", line)
            return version.group(1) if version else "installed"
    return "missing"


def uninstall(pkg):
    if not PACKAGE.fullmatch(pkg) or pkg==HELPER:
        return "invalid"
    try:
        if not activity(pkg):
            return "missing"
        args = ["-a","android.intent.action.VIEW","-d","sailstore-remove:"+pkg]
        if COMPONENT not in command("/usr/bin/apkd-launcher","-q",*args):
            return "helper"
        command("/usr/bin/apkd-launcher",*args,HELPER+".apk",COMPONENT)
        return "requested"
    except (OSError,subprocess.SubprocessError):
        return "error"


def versions(pkg):
    if not PACKAGE.fullmatch(pkg):
        return dict(error=True, rows=[])
    try:
        request = Request("https://api.auroraoss.com/v1/exodus/"+pkg+"/versions",
                          headers={"User-Agent":"SailStore/0.1.0 (Sailfish OS)", "Accept":"application/json"})
        with urlopen(request, timeout=12) as response:
            data = json.loads(response.read(2**20))
        entries = {}
        for item in data["versions"]:
            code = item.get("versionCode")
            if type(code) is int and 0 < code <= 2147483647:
                entries[code] = dict(code=str(code), version=str(item.get("version") or "")[:100],
                                     date=str(item.get("date") or "")[:10])
        return dict(error=False, rows=[entries[k] for k in sorted(entries, reverse=True)])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return dict(error=True, rows=[])


def local_icon(parts):
    if len(parts) < 5:
        return ""
    folder = Path.home()/".local/share/apkd-bridge/launcherIcon"
    path = Path(parts[4])
    if path.parent == folder and path.suffix == ".png" and path.is_file() and not path.is_symlink():
        return path.as_uri()
    return ""


def artwork(url, size):
    return icon(url).split("=")[0]+"=s"+str(size) if icon(url) else ""


def app_info(pkg, german):
    import transfer
    if not PACKAGE.fullmatch(pkg):
        return {}
    try:
        data = transfer.resolve("--info", german, [pkg])
        if not data["title"]:
            return details(pkg, german)
        data["icon"] = artwork(data["icon"], 192)
        data["shots"] = [artwork(url, 1000) for url in data["shots"] if icon(url)]
        text = re.sub(r"<(?:br\s*/?|/p|/li)>", "\n", data["description"], flags=re.I)
        data["description"] = html.unescape(re.sub("<[^>]+>", "", text)).strip()
        data["rating"] = "%.1f" % data["rating"] if data["rating"] else ""
        return data
    except (OSError, ValueError, StopIteration, KeyError, TypeError):
        return details(pkg, german)


def charts(category, chart, german, newest=False):
    import transfer
    try:
        if not re.fullmatch("[A-Z_]{1,48}", category) or chart not in (
                "TOP_SELLING_FREE", "TOP_SELLING_PAID", "TOP_GROSSING"):
            raise ValueError()
        items = transfer.resolve("--charts", german, [category, chart])
        rows = [dict(item, icon=artwork(item["icon"], 144)) for item in items
                if PACKAGE.fullmatch(item["pkg"])]
        if newest:
            import time
            rows = sorted((r for r in rows if r.get("released")),key=lambda r:-r["released"])
            for r in rows:
                date = time.strftime("%d.%m.%Y" if german else "%Y-%m-%d",time.gmtime(r["released"]/1000))
                r["info"] = date+" · "+r["info"]
        return dict(rows=rows, error=False)
    except (OSError, ValueError, StopIteration, KeyError, TypeError):
        return dict(rows=[], error=True)


LIBRARY = Path.home()/".config/io.github.len_aga/SailStore/library.json"


def library(action="", value=None):
    try:
        data = json.loads(LIBRARY.read_text())
    except FileNotFoundError:
        data = dict(history=[], favorites=[])
    if not action:
        return data
    if action == "clear":
        data["history"] = []
    elif action == "search":
        term = value.strip()[:120]
        data["history"] = [term]+[q for q in data["history"] if q.casefold()!=term.casefold()][:19]
    elif action == "favorite" and PACKAGE.fullmatch(value["pkg"]):
        items = data["favorites"]
        remaining = [row for row in items if row["pkg"] != value["pkg"]]
        if len(remaining) == len(items):
            remaining.insert(0, dict(source=value.get("source","play"),pkg=value["pkg"], title=value["title"], info=value["pkg"],
                                     icon=icon(value.get("icon", ""))))
        data["favorites"] = remaining
    else:
        raise ValueError("Invalid action")
    LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    temp = LIBRARY.with_suffix(".tmp")
    temp.write_text(json.dumps(data))
    temp.chmod(0o600)
    temp.replace(LIBRARY)
    return data


def detail_update(pkg, local_version, german, repo):
    """Check only the selected app without changing the bulk update queue."""
    import updates
    import transfer
    import fdroid
    import preferences
    if not local_version or not PACKAGE.fullmatch(pkg):
        return dict(status="unknown")
    try:
        if pkg in updates.exclusions():
            return dict(status="excluded")
        if repo:
            if not preferences.get()["fdroid"]:
                return dict(status="disabled")
            item = fdroid.apps()[pkg]
            remote, code = item["version"], str(item["number"])
            eligible = True  # fdroid.apps() already filters by SDK and ABI.
        else:
            if preferences.read(fdroid.SOURCES).get(pkg):
                return dict(status="other")
            offers = transfer.resolve("--updates", german, [pkg])
            item = next(o for o in offers if o["pkg"] == pkg)
            remote, code, eligible = item["version"], item["code"], item["eligible"]
        if not isinstance(remote, str) or not remote or not str(code).isdigit():
            return dict(status="unknown")
        return dict(status=updates.compare(local_version, remote) if eligible else "unsupported",
                    remote=remote, code=str(code))
    except (ValueError, OSError, StopIteration, KeyError, TypeError, subprocess.SubprocessError):
        return dict(status="unknown")


def download_update(pkg, german, repo, code, remote):
    import transfer
    return transfer.start(pkg, german, (code, remote), repo=repo)
