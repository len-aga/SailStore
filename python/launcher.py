import os
import sys

if __name__ == "__main__":
    if sys.argv[1:] == ["sailstore:check"]:
        import preferences
        preferences.check()
    elif sys.argv[1:] == ["sailstore:self-test"]:
        import catalog
        import preferences
        import subprocess
        import transfer
        import tempfile
        from pathlib import Path

        for folder in (preferences.ROOT, Path.home()/".cache/io.github.len_aga/SailStore",
                       Path.home()/".local/share/io.github.len_aga/SailStore"):
            folder.mkdir(parents=True, exist_ok=True)
            print(folder, "persistent mount", os.path.ismount(folder), flush=True)
            with tempfile.TemporaryFile(dir=folder):
                pass
        info = catalog.local()
        print("Android", info["android"], "apps", len(info["rows"]), "error", info["error"], flush=True)
        print("Media", transfer.MEDIA.is_dir(), "helper", transfer.INSTALLER in catalog.command(
            "/usr/bin/apkd-launcher", "-q", "-a", "android.intent.action.VIEW", "-d", "sailstore-install:test"), flush=True)
        subprocess.run([transfer.JAVA, "-version"], check=True)
    else:
        os.execv("/usr/bin/sailfish-qml", ["sailfish-qml", "harbour-sailstore"])
