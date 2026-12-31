import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path.home()/".config/harbour-sailstore"
CONFIG = ROOT/"preferences.json"
LAST = ROOT/"last-check.json"
DEFAULT = dict(language="en", automatic=False, notify=True, wifi=False, archive=False, fdroid=False, showSystem=False, hours=24)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data),encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(path)


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def get():
    return dict(DEFAULT, **read(CONFIG))


def load():
    return dict(settings=get(), last=read(LAST))


def save(data):
    old = get()
    if (data.get("language") not in ("system","de","en") or data.get("hours") not in (6,12,24)
            or any(type(data.get(k)) is not bool for k in ("automatic","notify","wifi","archive","fdroid","showSystem"))):
        return dict(error=True, settings=old)
    try:
        write(CONFIG, {k:data[k] for k in DEFAULT})
        if old["automatic"] != data["automatic"]:
            subprocess.run(["systemctl","--user","daemon-reload"], check=True, timeout=15)
            operation = "enable" if data["automatic"] else "disable"
            subprocess.run(["systemctl","--user",operation,"--now","sailstore-check.timer"],
                           timeout=15, check=True, capture_output=True)
        return load()
    except (OSError, subprocess.SubprocessError):
        write(CONFIG, old)
        return dict(error=True, settings=old)


def wireless():
    try:
        routes = [line.split() for line in Path("/proc/net/route").read_text().splitlines()[1:]]
        primary = min((r for r in routes if r[1]=="00000000" and int(r[3],16)&1),
                      key=lambda r:int(r[6]))
        if primary[0].startswith("wlan") and Path("/sys/class/net",primary[0],"operstate").read_text().strip()=="up":
            return primary[0]
    except (OSError, ValueError, IndexError):
        pass
    return ""


def interface():
    if not get()["wifi"]:
        return []
    name = wireless()
    if not name:
        raise ValueError("wifi")
    return ["--interface","if!"+name]


def check():
    import updates
    cfg = get()
    last = read(LAST)
    now = int(time.time())
    if not cfg["automatic"] or now-last.get("at",0) < cfg["hours"]*3600:
        return
    if cfg["wifi"] and not wireless():
        return
    german = cfg["language"]=="de" or (cfg["language"]=="system" and os.getenv("LANG","").startswith("de"))
    result = updates.scan(True,german)
    if not result["rows"] or any(r["status"]=="network" for r in result["rows"]):
        return
    if not get()["automatic"]:
        return
    count = result["count"]
    if count and get()["notify"]:
        message = ("Verfügbare Updates" if german else "Available updates")+" · "+str(count)
        subprocess.run(["gdbus","call","--session","--dest","org.freedesktop.Notifications",
                        "--object-path","/org/freedesktop/Notifications","--method",
                        "org.freedesktop.Notifications.Notify","SailStore","0","harbour-sailstore",
                        "SailStore",message,"[]","{}","0"],capture_output=True, timeout=12, check=True)
    write(LAST, dict(at=now,count=count))


if __name__ == "__main__":
    check()


def open_apk(url):
    import http.client
    import socket
    import urllib.request
    bound = interface()
    if not bound:
        return urllib.request.urlopen(url,timeout=20)

    class Wireless(http.client.HTTPSConnection):
        def connect(self):
            def connect_bound(address, timeout, source_address):
                host, port = address
                for family, kind, proto, _, addr in socket.getaddrinfo(host,port,socket.AF_INET,socket.SOCK_STREAM):
                    sock = socket.socket(family,kind,proto)
                    try:
                        sock.settimeout(timeout)
                        sock.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,bound[-1][3:].encode())
                        sock.connect(addr)
                        return sock
                    except OSError:
                        sock.close()
                raise OSError("Wireless connection unavailable")
            self._create_connection = connect_bound
            super().connect()

    class Handler(urllib.request.HTTPSHandler):
        def https_open(self, request):
            return self.do_open(Wireless,request)

    class Secure(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if not newurl.startswith("https://"):
                raise ValueError("integrity")
            return super().redirect_request(req,fp,code,msg,headers,newurl)

    return urllib.request.build_opener(Handler(),Secure()).open(url, timeout=20)
