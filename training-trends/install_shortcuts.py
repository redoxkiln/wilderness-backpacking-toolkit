"""Put a Training Trends icon on the Windows desktop and in the Start menu.

    python install_shortcuts.py              desktop + Start menu
    python install_shortcuts.py --startup    also start it (quietly, no page) when you sign in
    python install_shortcuts.py --remove     take the icons away again

Run it once. The icon starts Training Trends with no console window and opens it in your
browser; clicking it again while the app runs just opens the page. To keep it on the
taskbar, right-click the Start menu entry and choose "Pin to taskbar".
Nothing is installed: the icons are plain Windows shortcuts to this folder.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "Training Trends"


def pythonw() -> Path:
    """The windowless Python: the project's .venv first, then the one running this script."""
    # Training Trends needs nothing beyond plain Python, so the route planner's .venv works too.
    for p in (ROOT / ".venv" / "Scripts" / "pythonw.exe", ROOT.parent / "sierra-route-planner" / ".venv" / "Scripts" / "pythonw.exe",
              Path(sys.executable).with_name("pythonw.exe")):
        if p.exists():
            return p
    found = shutil.which("pythonw") or shutil.which("pyw")
    if found:
        return Path(found)
    sys.exit("Could not find pythonw.exe. Run this with the Python that runs the route planner.")


def folders() -> dict:
    appdata = Path(os.environ["APPDATA"])
    programs = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return dict(desktop=desktop(), start=programs, startup=programs / "Startup")


def desktop() -> Path:
    # The real Desktop can be moved (e.g. into OneDrive), so ask Windows.
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                         capture_output=True, text=True)
    p = out.stdout.strip()
    return Path(p) if p else Path.home() / "Desktop"


def ps_quote(s) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def make_shortcut(lnk: Path, args: str):
    script = "; ".join([
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut(%s)" % ps_quote(lnk),
        "$s.TargetPath = %s" % ps_quote(pythonw()),
        "$s.Arguments = %s" % ps_quote(args),
        "$s.WorkingDirectory = %s" % ps_quote(ROOT),
        "$s.IconLocation = %s" % ps_quote(str(ROOT / "trends" / "app" / "icon.ico") + ",0"),
        "$s.Description = 'See ten years of workouts, heart rate and training before trips'",
        "$s.Save()",
    ])
    lnk.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
    print("Made", lnk)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--startup", action="store_true", help="also start the app quietly when you sign in")
    ap.add_argument("--remove", action="store_true", help="remove the icons this script made")
    a = ap.parse_args(argv)
    if os.name != "nt":
        sys.exit("This makes Windows shortcuts. On other systems run: python trends_app.py")
    f = folders()
    app = '"%s"' % (ROOT / "trends_app.py")
    places = [(f["desktop"], app), (f["start"], app)]
    if a.startup or a.remove:
        places.append((f["startup"], app + " --no-browser"))
    for folder, args in places:
        lnk = folder / f"{NAME}.lnk"
        if a.remove:
            if lnk.exists():
                lnk.unlink()
                print("Removed", lnk)
        else:
            make_shortcut(lnk, args)
    if not a.remove:
        print(f"\nDone. Double-click '{NAME}' on the desktop, or find it in the Start menu.")


if __name__ == "__main__":
    main()
