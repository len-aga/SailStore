import hashlib
import os
import stat
import manifest
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit
import preferences
import fdroid
import zipfile

from catalog import PACKAGE, HELPER, command
import secrets

JAVA = "/usr/share/harbour-java-runtime/bin/java"
BRIDGE = Path(__file__).resolve().parents[1]/"bridge"
_state = dict(stage="idle")
_cancel = threading.Event()
_job = None
_pending = None


def state():
    return _state.copy()


def update(stage, **data):
    global _state
    _state = dict(stage=stage, **data)


def cancel():
    _cancel.set()


def discard():
    global _pending
    if _job and _job.is_alive():
        return False
    clear_stage()
    if _pending:
        if _pending[0] is not None:
            _pending[0].cleanup()
        _pending = None
    update("idle")
    return True


def resolve(pkg, german, packages=()):
    sdk = next(line.split("=")[1] for line in Path("/opt/appsupport/build.prop").read_text().splitlines()
               if line.startswith("ro.build.version.sdk="))
    cmd = [JAVA, "-Xmx128m", "-cp", str(BRIDGE/"play.jar")+":"+str(BRIDGE/"lib/*"),
           "PlayKt", pkg, sdk, "de" if german else "en"] + list(packages)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        deadline = time.monotonic()+70
        while True:
            if (not pkg.startswith("--") and _cancel.is_set()) or time.monotonic()>deadline:
                proc.kill()
                raise ValueError("network")
            try:
                reply = proc.communicate(timeout=0.25)[0]
                break
            except subprocess.TimeoutExpired:
                continue
        if proc.returncode:
            raise ValueError("unsupported" if proc.returncode==3 else "network")
        return json.loads(reply)


def validate(files, repo=False):
    if not files or len(files)>100 or sum(f["type"]=="BASE" for f in files)!=1:
        raise ValueError("unsupported")
    for f in files:
        url = urlsplit(f["url"])
        if (f["type"] not in ("BASE","SPLIT") or f["size"]<=0 or
                not re.fullmatch("[a-fA-F0-9]{64}",f["sha256"]) or url.scheme!="https" or
                not (url.hostname=="f-droid.org" if repo else url.hostname=="play.googleapis.com" or (url.hostname or "").endswith(".googleusercontent.com"))):
            raise ValueError("unsupported")
    return sorted(files,key=lambda f:f["type"]!="BASE")


def verify(path, file):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream,"sha256").hexdigest()
    if digest!=file["sha256"].lower() or path.stat().st_size!=file["size"]:
        raise ValueError("integrity")
    with zipfile.ZipFile(path) as apk:
        if "AndroidManifest.xml" not in apk.namelist():
            raise ValueError("integrity")


def download(pkg, german, expected=None, code="", repo=False):
    global _pending
    tmp = None
    try:
        preferences.interface()
        try:
            info = fdroid.offer(pkg) if repo else resolve(pkg, german, [code]) if code else resolve(pkg,german)
        except ValueError as exc:
            if code and not _cancel.is_set():
                raise ValueError("unavailable") from exc
            raise
        if expected and (info["code"], info["version"]) != expected:
            raise ValueError("changed")
        files = validate(info["files"],repo)
        total = sum(f["size"] for f in files)
        folder = Path.home()/"Downloads"
        folder.mkdir(exist_ok=True)
        if shutil.disk_usage(folder).free < total+32*1024**2:
            raise ValueError("space")
        tmp = tempfile.TemporaryDirectory(prefix=".sailstore-",dir=folder)
        parts = []
        done = 0
        for index,f in enumerate(files):
            if _cancel.is_set():
                raise ValueError("cancelled")
            path = Path(tmp.name)/("base.apk" if not index else "split%d.apk"%index)
            update("loading",done=done,total=total,index=index+1,count=len(files))
            with preferences.open_apk(f["url"]) as response, path.open("xb") as out:
                if urlsplit(response.geturl()).scheme!="https":
                    raise ValueError("integrity")
                while True:
                    if _cancel.is_set():
                        raise ValueError("cancelled")
                    chunk = response.read(128*1024)
                    if not chunk:
                        break
                    if out.tell()+len(chunk)>f["size"]:
                        raise ValueError("integrity")
                    out.write(chunk)
                    done += len(chunk)
                    update("loading",done=done,total=total,index=index+1,count=len(files))
            verify(path,f)
            if (repo or code or expected) and not parts:
                try:
                    package, actual, version = manifest.identity(path)
                except Exception as exc:
                    raise ValueError("integrity") from exc
                if package != pkg or actual != (info["code"] if repo else code or expected[0]):
                    raise ValueError("changed")
                if code:
                    info["version"] = version or info["version"] or "Code "+code
            parts.append((path,f))
        if _cancel.is_set():
            raise ValueError("cancelled")
        minimum = manifest.minimum_sdk(parts[0][0])
        archived = failed = False
        if preferences.get().get("archive"):
            try:
                import apk_archive
                apk_archive.save(pkg, parts, repo, info["version"])
                archived = True
            except Exception:
                failed = True
        _pending = (tmp,pkg,parts,info)
        tmp = None
        update("ready",archived=archived,archiveFailed=failed,minimum=minimum,repo=repo,code=code,version=info["version"],total=total,count=len(parts))
    except Exception as exc:
        error = str(exc)
        update("cancelled" if _cancel.is_set() else error if error in ("space","integrity","unsupported","changed","unavailable","wifi") else "network")
    finally:
        if tmp:
            tmp.cleanup()


def from_fdroid(pkg, german, expected=None):
    return start(pkg,german,expected,repo=True)


def specific(pkg, german, code):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", code) or int(code)>2147483647:
        return False
    return start(pkg, german, code=code)


def start(pkg, german, expected=None, code="", repo=False):
    global _job
    if not PACKAGE.fullmatch(pkg) or not discard():
        return False
    _cancel.clear()
    update("resolving")
    _job = threading.Thread(target=download,args=(pkg,german,expected,code,repo),daemon=True)
    _job.start()
    return True


_stage = None
MEDIA = Path.home()/"android_storage/Android/media"/HELPER
INSTALLER = HELPER+"/"+HELPER+".InstallActivity"


def prepare_media():
    # Sailjail can create the helper directory with mode 2700. AppSupport
    # needs group access to reach the individual installation/backup jobs.
    MEDIA.mkdir(mode=0o770, exist_ok=True)
    if MEDIA.resolve() != MEDIA:
        raise OSError("Unexpected helper directory")
    fd = os.open(MEDIA, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        info = os.fstat(fd)
        if info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) != 0o2770:
            os.fchmod(fd, 0o2770)
    finally:
        os.close(fd)


def clear_stage():
    global _stage
    if _stage:
        shutil.rmtree(_stage,ignore_errors=True)
        _stage = None


def status():
    if not _stage:
        return ""
    try:
        with (_stage/"status").open() as stream:
            value = stream.read(20)
        if value=="success" and _pending and _state.get("repo") is not None:
            fdroid.record(_pending[1], bool(_state.get("repo")))
        return value if value in ("success","cancelled","permission","error") else ""
    except OSError:
        return ""


def android_install(pkg):
    global _stage
    if not _pending or pkg!=_pending[1] or _state["stage"]!="ready" or not PACKAGE.fullmatch(pkg):
        return "error"
    clear_stage()
    token = secrets.token_hex(16)
    args = ["-a","android.intent.action.VIEW","-d","sailstore-install:"+token]
    launcher = "/usr/bin/apkd-launcher"
    try:
        if INSTALLER not in command(launcher,"-q",*args):
            return "helper"
        prepare_media()
        folder = MEDIA/token
        folder.mkdir(mode=0o770)
        _stage = folder
        hashes = []
        for i,(path,f) in enumerate(_pending[2]):
            verify(path,f)
            target = folder/("base.apk" if not i else "split%d.apk"%i)
            with path.open("rb") as src,target.open("xb") as dst:
                shutil.copyfileobj(src,dst,1024*1024)
            target.chmod(0o660)
            hashes.append(f["sha256"])
        meta = folder/"request.json"
        with meta.open("x") as stream:
            json.dump(dict(package=pkg,hashes=hashes),stream)
        meta.chmod(0o660)
        folder.chmod(0o2770)
        command(launcher,*args,HELPER+".apk",INSTALLER)
        return "requested"
    except (OSError,ValueError,subprocess.SubprocessError,zipfile.BadZipFile):
        clear_stage()
        return "error"


def save_archive():
    import apk_archive
    if _pending and _state.get("stage") == "ready":
        try:
            apk_archive.save(_pending[1], _pending[2], _state["repo"], _state["version"])
            _state["archived"] = True
            return True
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            pass
    return False


def open_archive(key):
    global _pending
    import apk_archive
    if not discard():
        return {}
    try:
        entry, parts = apk_archive.load(key)
        _pending = (None, entry["pkg"], parts, entry)
        update("ready", archived=True, pkg=entry["pkg"], repo=entry["repo"],
               code=entry["code"], version=entry["version"], count=len(parts),
               minimum=manifest.minimum_sdk(parts[0][0]), total=sum(f["size"] for _, f in parts))
        return state()
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile):
        return {}


_backup = None


def backup_start(pkg, german):
    global _backup
    if _backup or not PACKAGE.fullmatch(pkg):
        return "error"
    token = secrets.token_hex(16)
    args = ["-a","android.intent.action.VIEW","-d","sailstore-backup:"+token]
    launcher = "/usr/bin/apkd-launcher"
    activity = HELPER+"/"+HELPER+".BackupActivity"
    folder = MEDIA/token
    try:
        if activity not in command(launcher,"-q",*args):
            return "helper"
        prepare_media()
        folder.mkdir(mode=0o770)
        folder.chmod(0o2770)
        _backup = folder, pkg, time.monotonic()+300
        (folder/"package").write_text(pkg)
        (folder/"package").chmod(0o660)
        if german:
            (folder/"de").touch()
        command(launcher,*args,HELPER+".apk",activity)
        return "requested"
    except (OSError, subprocess.SubprocessError):
        if _backup:
            shutil.rmtree(folder,ignore_errors=True)
            _backup = None
        return "error"


def backup_poll():
    global _backup
    import apk_archive
    if not _backup:
        return "error"
    folder, pkg, deadline = _backup
    result = folder/"status"
    if time.monotonic() < deadline and (not result.exists() or not result.stat().st_size):
        return "waiting"
    try:
        status = (folder/"status").read_text()
        if status!="success":
            return "cancelled" if status=="cancelled" else "error"
        count, source = (folder/"result").read_text().split()
        if not 1 <= int(count) <= 100:
            return "error"
        repo = {"fdroid":True,"play":False}.get(source, preferences.read(fdroid.SOURCES).get(pkg))
        apk_archive.collect([folder/f"{i}.apk" for i in range(int(count))],repo,pkg)
        if repo is not None:
            fdroid.record(pkg,repo)
        return "success"
    except Exception:
        return "error"
    finally:
        shutil.rmtree(folder,ignore_errors=True)
        _backup = None
