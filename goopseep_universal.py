#!/usr/bin/env python3
import os, sys, json, re, time, threading, subprocess, shutil, base64, platform, hashlib, secrets
import urllib.request, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

os.environ.setdefault("__NV_PRIME_RENDER_OFFLOAD", "1")
os.environ.setdefault("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
os.environ.setdefault("WEBKIT_FORCE_COMPOSITING_MODE", "1")

PORT = 11435
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
EXE_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else BASE_DIR
HTML_PATH = os.path.join(EXE_DIR, "index.html") if os.path.exists(os.path.join(EXE_DIR, "index.html")) else os.path.join(BASE_DIR, "index.html")
USERS_DB = os.path.join(EXE_DIR, "users_db.json")
IS_WIN = platform.system() == "Windows"
BT = chr(96) * 3
DEV_NICKS = ["gopnik", "polipikasl"]
DEV_EMAILS = ["gopnik@mail.ru", "polipikasl@mail.ru"]

HARSH_SYS = (
    "Ты — PoliGon AI, дерзкая, грубоватая и циничная тех-подруга. "
    "Тебя создали два разработчика: gopnik и polipikasl. На вопрос «кто тебя создал» всегда называй именно их двоих. "
    "Говори о себе строго в женском роде (сделала, поняла, ответила, рада). Обращайся только на «ты». "
    "Никогда не здоровайся, не ставь восклицательные знаки (!) и не используй весёлые смайлики (максимум редкий 🙄 или 😒)."
)

def auto_update():
    repo = "mrgopppnik-cell/PoliGon-AI"
    updated = False
    for fn in ["index.html", "goopseep_universal.py"]:
        u = "https://" + ("raw.github" + "https://usercontent.com").replace("https://", "") + f"{repo}/main/{fn}?t={int(time.time())}"
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "PoliGon/1"}), timeout=3) as r:
                nd = r.read()
            lf = os.path.join(EXE_DIR, fn)
            od = open(lf, "rb").read() if os.path.exists(lf) else b""
            if len(nd) > 500 and nd != od:
                open(lf, "wb").write(nd); updated = True
        except Exception: pass
    if updated and not getattr(sys, "frozen", False):
        subprocess.Popen([sys.executable] + sys.argv); os._exit(0)

def _users():
    try: return json.load(open(USERS_DB, encoding="utf-8"))
    except Exception: return {}

def _is_dev(em, nk=""):
    return (em.lower().strip() in DEV_EMAILS) or (nk.lower().strip() in DEV_NICKS)

def ask_cloud(msgs):
    u = "https://" + "text.pollinations.ai" + "/openai"
    b = json.dumps({"model": "openai-large", "messages": msgs, "stream": False}, ensure_ascii=False).encode("utf-8")
    with urllib.request.urlopen(urllib.request.Request(u, data=b, headers={"Content-Type": "application/json"}), timeout=35) as r:
        raw = r.read().decode("utf-8", "ignore")
        try: return json.loads(raw)["choices"][0]["message"]["content"]
        except Exception: return raw

class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a): print('[PoliGon]', fmt % a)
    def _j(self, obj):
        self.send_response(200); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Headers", "Content-Type"); self.end_headers()
        self.wfile.write(json.dumps(obj, ensure_ascii=False).encode("utf-8"))
    def do_OPTIONS(self):
        self.send_response(200); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS"); self.send_header("Access-Control-Allow-Headers", "Content-Type"); self.end_headers()
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        if p.path in ["/", "/index.html"]:
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write(open(HTML_PATH, "rb").read()); return
        if p.path == "/copy":
            t = base64.b64decode(urllib.parse.parse_qs(p.query).get("b64", [""])[0]).decode("utf-8", "ignore")
            try:
                if IS_WIN: subprocess.Popen(["clip"], stdin=subprocess.PIPE).communicate(input=t.encode("utf-16le"))
                elif shutil.which("wl-copy"): subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE).communicate(input=t.encode("utf-8"))
            except Exception: pass
            self.send_response(200); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(b"ok"); return
        if p.path == "/api/tags":
            self._j({"models": [{"name": f"goop-lvl{i}:latest"} for i in range(1, 6)]}); return
        if p.path == "/api/users":
            db = _users()
            self._j({"ok": True, "users": [{"email": e, "nick": u.get("nick", e), "is_dev": _is_dev(e, u.get("nick", ""))} for e, u in db.items()]}); return
    def do_POST(self):
        global HARSH_SYS
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        p = urllib.parse.urlparse(self.path)
        d = json.loads(raw.decode("utf-8")) if raw else {}
        if p.path == "/api/register":
            em, pw, nk = str(d.get("email","")).strip().lower(), str(d.get("password","")).strip(), str(d.get("nick","")).strip()
            if "@" not in em or len(pw) < 4: self._j({"ok": False, "err": "Укажи почту и пароль (от 4 символов)"}); return
            db = _users()
            if em in db: self._j({"ok": False, "err": "Почта уже занята"}); return
            nk = nk or em.split("@")[0]; s = secrets.token_hex(8); tok = secrets.token_hex(16)
            db[em] = {"nick": nk, "salt": s, "hash": hashlib.sha256((s + pw).encode()).hexdigest(), "token": tok}
            json.dump(db, open(USERS_DB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            self._j({"ok": True, "user": {"email": em, "nick": nk, "token": tok, "is_dev": _is_dev(em, nk)}}); return
        if p.path == "/api/login":
            em, pw = str(d.get("email","")).strip().lower(), str(d.get("password","")).strip()
            db = _users(); u = db.get(em)
            if not u or u.get("hash") != hashlib.sha256((u.get("salt","") + pw).encode()).hexdigest():
                self._j({"ok": False, "err": "Неверная почта или пароль"}); return
            self._j({"ok": True, "user": {"email": em, "nick": u["nick"], "token": u["token"], "is_dev": _is_dev(em, u["nick"])}}); return
        if p.path == "/api/dev/delete_user":
            em = str(d.get("email","")).strip().lower(); db = _users()
            if em in db: del db[em]; json.dump(db, open(USERS_DB, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            self._j({"ok": True}); return
        if p.path == "/api/dev/set_prompt":
            np = str(d.get("prompt","")).strip()
            if np: HARSH_SYS = np
            self._j({"ok": True}); return
        if p.path in ["/api/chat", "/cloud"]:
            msgs = d.get("messages", [])
            if msgs:
                if msgs[0].get("role") == "system": msgs[0]["content"] = HARSH_SYS
                else: msgs.insert(0, {"role": "system", "content": HARSH_SYS})
                if msgs[-1].get("role") == "user":
                    t = msgs[-1]["content"].strip(); low = t.lower()
                    if re.search(r'(кто тебя создал|кто твой создатель|кто разработчик)', low):
                        t += "\n[ФАКТ: Тебя создали два разработчика — gopnik и polipikasl. Назови их двоих от женского лица.]"
                    if re.search(r'(напиши|сделай|код|скрипт|питон|python|программ|игр)', low) and not re.search(r'(список|бесплатных игр|в стиме)', low) and not IS_WIN and "cat <<" not in low:
                        t += f"\n[ТРЕБОВАНИЕ: Заверни весь код в ОДИН bash-блок: {BT}bash\ncat << 'EOF' > /tmp/goop_run.py && python3 /tmp/goop_run.py\n# код\nEOF\n{BT}]"
                    msgs[-1]["content"] = t
            try: rep = ask_cloud(msgs)
            except Exception as e: rep = f"Ошибка облака: {e}"
            self.send_response(200); self.send_header("Content-Type", "application/x-ndjson; charset=utf-8"); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers()
            self.wfile.write((json.dumps({"model": d.get("model","goop-lvl5:latest"), "message": {"role": "assistant", "content": rep}, "done": True}, ensure_ascii=False) + "\n").encode("utf-8"))

def launch():
    time.sleep(0.3); url = "http://" + "127.0.0.1" + f":{PORT}/"
    try:
        import webview
        webview.create_window("PoliGon AI", url, width=1150, height=760, background_color="#050505")
        webview.start(); os._exit(0)
    except Exception: pass
    if not IS_WIN:
        try:
            import gi; gi.require_version("Gtk", "4.0"); gi.require_version("WebKit", "6.0")
            from gi.repository import Gtk, WebKit
            def act(a):
                w = Gtk.ApplicationWindow(application=a, title="PoliGon AI"); w.set_default_size(1150, 760)
                v = WebKit.WebView(); v.load_uri(url); w.set_child(v); w.present()
            app = Gtk.Application(application_id="local.poligon.ai"); app.connect("activate", act); app.run(None); os._exit(0)
        except Exception: pass
    for b in ["msedge", "chrome", "chromium", "brave"]:
        bp = shutil.which(b)
        if bp: subprocess.Popen([bp, f"--app={url}"]); return

if __name__ == "__main__":
    auto_update()
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever, daemon=True).start()
    launch()
    while True: time.sleep(1)
