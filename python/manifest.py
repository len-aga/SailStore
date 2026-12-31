"""Read identity and minimum SDK of an Android binary XML manifest."""
import struct
import zipfile


def identity(path):
    return _read(path, False)


def minimum_sdk(path):
    # Missing or preview SDK values must never imply compatibility.
    try:
        return _read(path, True)
    except (ValueError, KeyError, IndexError, struct.error, OSError, zipfile.BadZipFile):
        return 0


def _read(path, sdk_only):
    with zipfile.ZipFile(path) as apk:
        if apk.getinfo("AndroidManifest.xml").file_size > 8*1024**2:
            raise ValueError("integrity")
        data = apk.read("AndroidManifest.xml")

    def read(fmt, offset):
        return struct.unpack_from("<"+fmt, data, offset)

    def string(index):
        if index >= count:
            raise ValueError("integrity")
        pos = base + read("I", offsets+4*index)[0]
        if flags & 256:
            pos += 2 if data[pos] & 128 else 1
            size = data[pos]
            pos += 1
            if size & 128:
                size = ((size & 127) << 8) | data[pos]
                pos += 1
            return data[pos:pos+size].decode()
        size = read("H", pos)[0]
        if size & 32768:
            raise ValueError("integrity")
        return data[pos+2:pos+2+size*2].decode("utf-16le")

    kind, pos, _ = read("HHI", 0)
    if kind != 3:
        raise ValueError("integrity")
    count = depth = 0
    while pos < len(data):
        kind, header, size = read("HHI", pos)
        if size < max(header, 8) or pos+size > len(data):
            raise ValueError("integrity")
        if kind == 1:
            count, _, flags, start = read("4I", pos+8)
            offsets, base = pos+header, pos+start
        elif kind == 0x103:
            depth -= 1
            if depth <= 0:
                break
        elif kind == 0x102:
            root = pos+header
            name, start, stride, length = read("IHHH", root+4)
            tag = string(name)
            if depth == 0 and tag != "manifest":
                break
            depth += 1
            if sdk_only and (depth != 2 or tag != "uses-sdk"):
                pos += size
                continue
            if stride < 20 or length > 1024 or start < 20 or root+start+length*stride > pos+size:
                break
            attrs = {}
            for i in range(length):
                ns, key, _, _, _, typ, value = read("IIIHBBI", root+start+i*stride)
                if sdk_only:
                    if (string(key) == "minSdkVersion" and ns != 0xffffffff
                            and string(ns) == "http://schemas.android.com/apk/res/android"
                            and typ in (16, 17) and 0 < value < 10000):
                        return value
                    continue
                attrs[string(key)] = string(value) if typ == 3 else value
            if sdk_only:
                return 0
            return attrs.get("package"), str(attrs.get("versionCode")), str(attrs.get("versionName") or "")
        pos += size
    raise ValueError("integrity")
