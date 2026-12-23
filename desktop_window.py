import os, sys, time, socket, threading, subprocess, urllib.request, ssl
from pathlib import Path
import webview

ROOT = Path(r"C:\Jarvis_System")
CERT = ROOT / "certs" / "cert.pem"
KEY  = ROOT / "certs" / "key.pem"

def port_open(port=8000):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0

def start_backend():
    if port_open(8000):
        return None
    cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
    if CERT.exists() and KEY.exists():
        cmd += ["--ssl-keyfile", str(KEY), "--ssl-certfile", str(CERT)]
    return subprocess.Popen(cmd, cwd=str(ROOT), creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)

def wait_server(timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if port_open(8000):
            return True
        time.sleep(0.25)
    return False

class Api:
    def __init__(self, win):
        self.win = win
        self.overlay = False
    def toggle_overlay(self):
        self.overlay = not self.overlay
        self.win.on_top = self.overlay
        return {"overlay": self.overlay}
    def toggle_fullscreen(self):
        self.win.toggle_fullscreen()
        return {"ok": True}

def main():
    proc = start_backend()
    wait_server()
    scheme = "https" if (CERT.exists() and KEY.exists()) else "http"
    url = f"{scheme}://127.0.0.1:8000"
    win = webview.create_window("JARVIS", url, width=1180, height=780, min_size=(420, 520))
    api = Api(win)
    win.expose(api.toggle_overlay, api.toggle_fullscreen)

    def inject_hotkeys():
        time.sleep(1.2)
        js = """
        if (!document.getElementById('jarvis-win-bar')) {
          const bar = document.createElement('div');
          bar.id = 'jarvis-win-bar';
          bar.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:99999;display:flex;gap:6px;background:rgba(15,23,42,.92);border:1px solid #38bdf8;padding:6px 8px;border-radius:10px;';
          bar.innerHTML = '<button id="j-ov" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:6px;padding:4px 8px;cursor:pointer;font-size:12px;">Overlay</button><button id="j-fs" style="background:#38bdf8;color:#06101a;border:none;border-radius:6px;padding:4px 8px;font-weight:700;cursor:pointer;font-size:12px;">Vollbild</button>';
          document.body.appendChild(bar);
          document.getElementById('j-ov').onclick = () => window.pywebview?.api?.toggle_overlay?.();
          document.getElementById('j-fs').onclick = () => window.pywebview?.api?.toggle_fullscreen?.();
        }
        """
        try: win.evaluate_js(js)
        except Exception: pass

    threading.Thread(target=inject_hotkeys, daemon=True).start()
    webview.start(ssl=True if scheme == "https" else False)
    if proc and proc.poll() is None:
        proc.terminate()

if __name__ == "__main__":
    main()
