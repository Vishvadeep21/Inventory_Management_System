"""
Peiro Atelier — standalone app entrypoint.

- Dev:  python peiro_app.py
- Packaged: PeiroAtelier.exe (double-click)

Starts the local web server and opens the default browser.
No Python install required when distributed as .exe.
"""

from __future__ import annotations

import socket
import sys
import threading
import time
import webbrowser

import uvicorn

from app import __version__
from app.config import HOST, PORT, ensure_runtime_files, is_frozen, writable_root


def local_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


def open_browser_later(url: str, delay: float = 1.4) -> None:
    def _open() -> None:
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    ensure_runtime_files()

    # Import app after runtime folders exist (DB path ready)
    from app.main import app

    url = f"http://127.0.0.1:{PORT}"
    home = writable_root()
    mode = "Windows app (.exe)" if is_frozen() else "Developer mode"

    print("=" * 60)
    print(f"  Peiro Atelier Inventory  v{__version__}")
    print(f"  {mode}")
    print("=" * 60)
    print(f"  Open in browser:  {url}")
    print(f"  Data folder:      {home / 'data'}")
    print()
    print("  Keep this window open while using the inventory.")
    print("  Close this window to stop the app.")
    print("=" * 60)

    open_browser_later(url)

    # Pass app object (required for PyInstaller — no import-string reload)
    uvicorn.run(
        app,
        host=HOST,
        port=PORT,
        log_level="info",
        access_log=False,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Peiro Atelier] Stopped.")
        sys.exit(0)
    except OSError as exc:
        # Common: port already in use
        print("\n[Peiro Atelier] Could not start.")
        print(f"  {exc}")
        print(f"  Is another copy already running on port {PORT}?")
        print("  Close the other window, or restart the PC, then try again.")
        input("\nPress Enter to close…")
        sys.exit(1)
