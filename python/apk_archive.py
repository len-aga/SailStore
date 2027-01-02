"""Private, content-addressed sets of verified base and split APKs."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import time

import catalog
import manifest
import preferences

ROOT = Path.home()/".local/share/io.github.len_aga/SailStore/archive"


def folder(key):
    if not re.fullmatch("[0-9a-f]{64}", key) or ROOT.is_symlink():
        raise ValueError("archive")
    path = ROOT/key
    if path.is_symlink():
        raise ValueError("archive")
    return path


def key_for(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def read(key):
    path = folder(key)
    meta = path/"entry.json"
    if meta.is_symlink() or meta.stat().st_size > 65536:
        raise ValueError("archive")
    entry = json.loads(meta.read_text())
    files = entry["files"]
    if (not 1 <= len(files) <= 100 or key_for(files) != key
            or not catalog.PACKAGE.fullmatch(entry["pkg"])
            or (entry["repo"] is not None and not isinstance(entry["repo"], bool))):
        raise ValueError("archive")
    return entry


_selected = ("", "")


def remember_title(pkg, title):
    global _selected
    _selected = (pkg, (title or "")[:200])


def listing():
    installed = {r["pkg"]: r["title"] for r in catalog.local()["rows"]}
    rows = []
    for path in ROOT.glob("*"):
        if not path.is_dir():
            continue
        try:
            entry = read(path.name)
            pkg = entry["pkg"]
            title = installed.get(pkg) or entry.get("title") or pkg
            if title != pkg and entry.get("title") != title:
                try:
                    preferences.write(path/"entry.json", dict(entry, title=title))
                except OSError:
                    pass
            rows.append(dict(key=path.name, pkg=pkg, title=title, version=entry["version"],
                             code=entry["code"], repo=entry["repo"], saved=entry["saved"],
                             total=sum(f["size"] for f in entry["files"])))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(rows, key=lambda row: -row["saved"])


def save(pkg, parts, repo, version):
    from transfer import verify
    package, code, name = manifest.identity(parts[0][0])
    if package != pkg or not code.isdigit():
        raise ValueError("integrity")
    files = [dict(size=f["size"], sha256=f["sha256"].lower()) for _, f in parts]
    key = key_for(files)
    target = folder(key)
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if target.exists():
        load(key)
        return key
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        for i, (src, _) in enumerate(parts):
            dest = Path(temp)/f"{i}.apk"
            shutil.copyfile(src, dest)
            verify(dest, files[i])
        title = next((r["title"] for r in catalog.local()["rows"] if r["pkg"]==pkg), _selected[1] if _selected[0]==pkg else "")
        entry = dict(pkg=pkg, title=title, code=code, version=version or name or code, repo=repo,
                     files=files, saved=int(time.time()))
        (Path(temp)/"entry.json").write_text(json.dumps(entry))
        Path(temp).rename(target)
    return key


def load(key):
    from transfer import verify
    entry = read(key)
    parts = []
    for i, f in enumerate(entry["files"]):
        path = folder(key)/f"{i}.apk"
        if path.is_symlink() or not path.is_file():
            raise ValueError("integrity")
        verify(path, f)
        parts.append((path, f))
    if manifest.identity(parts[0][0])[:2] != (entry["pkg"], entry["code"]):
        raise ValueError("integrity")
    return entry, parts


def remove(key):
    try:
        shutil.rmtree(folder(key))
        return True
    except (OSError, ValueError):
        return False


def export_entry(key):
    import zipfile
    try:
        entry, parts = load(key)
        downloads = Path.home()/"Downloads"
        downloads.mkdir(exist_ok=True)
        suffix = ".apk" if len(parts)==1 else ".apks"
        name = entry["pkg"]+"-"+entry["code"]
        if not entry["code"].isdigit():
            return ""
        with tempfile.TemporaryDirectory(dir=downloads) as tmp:
            out = Path(tmp)/"export"
            if len(parts)==1:
                shutil.copyfile(parts[0][0], out)
            else:
                with zipfile.ZipFile(out, "w") as bundle:
                    for i, (src, _) in enumerate(parts):
                        bundle.write(src, "base.apk" if not i else f"split{i}.apk")
            out.chmod(0o600)
            for i in range(1000):
                target = downloads/(name+("-"+str(i) if i else "")+suffix)
                try:
                    target.hardlink_to(out)
                    return target.name
                except FileExistsError:
                    continue
    except Exception:
        pass
    return ""


def collect(paths, repo=None, expected=None):
    if not 1 <= len(paths) <= 100:
        raise ValueError("archive")
    pkg, code, name = manifest.identity(paths[0])
    if not catalog.PACKAGE.fullmatch(pkg) or not code.isdigit() or (expected and pkg!=expected):
        raise ValueError("archive")
    parts = []
    for path in paths:
        if path.is_symlink() or not path.is_file() or manifest.identity(path)[:2] != (pkg,code):
            raise ValueError("archive")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        parts.append((path, dict(size=path.stat().st_size, sha256=digest)))
    return save(pkg, parts, repo, name)


def import_file(filename):
    import zipfile
    try:
        src = Path(filename)
        if not src.is_file() or src.is_symlink():
            return False
        ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            paths = []
            if src.suffix.lower() == ".apk":
                path = Path(temp)/"base.apk"
                shutil.copyfile(src, path)
                paths.append(path)
            elif src.suffix.lower() == ".apks":
                with zipfile.ZipFile(src) as bundle:
                    files = bundle.infolist()
                    if not 1 <= len(files) <= 100 or sum(f.file_size for f in files) > shutil.disk_usage(temp).free//2:
                        return False
                    if sorted(f.filename for f in files) != sorted(["base.apk"]+[f"split{i}.apk" for i in range(1,len(files))]):
                        return False
                    for i in range(len(files)):
                        name = "base.apk" if not i else f"split{i}.apk"
                        path = Path(temp)/name
                        with bundle.open(name) as source, path.open("xb") as dest:
                            shutil.copyfileobj(source,dest)
                        paths.append(path)
            else:
                return False
            collect(paths)
            return True
    except Exception:
        return False


def export_tool():
    """Copy the bundled exporter without changing user archive entries."""
    source = Path(__file__).resolve().parents[1]/"assets/SailStore-Exporter.apk"
    downloads = Path.home()/"Downloads"
    try:
        downloads.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=downloads) as tmp:
            out = Path(tmp)/source.name
            shutil.copyfile(source, out)
            out.chmod(0o600)
            for i in range(1000):
                target = downloads/(source.stem+("-"+str(i) if i else "")+".apk")
                try:
                    target.hardlink_to(out)
                    return target.name
                except FileExistsError:
                    continue
    except OSError:
        pass
    return ""
