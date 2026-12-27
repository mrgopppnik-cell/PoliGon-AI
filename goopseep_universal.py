#!/usr/bin/env python3
import os, sys, json, re, time, threading, subprocess, shutil, base64, platform, hashlib, secrets, ssl
import urllib.request, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PORT = 11435
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
HTML_PATH = os.path.join(BASE_DIR, "index.html")

SESS_FILE = os.path.join(BASE_DIR, "session.json")
def _save_sess(u):
    try: json.dump(u, open(SESS_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass
def _load_sess():
    try: return json.load(open(SESS_FILE, encoding="utf-8"))
    except Exception: return None

USERS_DB = os.path.join(BASE_DIR, "users_db.json")
IS_WIN = platform.system() == "Windows"
BT = chr(96) * 3
SSL_CTX = ssl._create_unverified_context()

DEV_NICKS = ["gopnik", "polipikasl"]
DEV_EMAILS = ["gopnik@mail.ru", "polipikasl@mail.ru"]

HARSH_SYS = (
    "Ты — PoliGon AI, дерзкая, грубоватая и циничная тех-подруга. "
    "Тебя создали два разработчика: gopnik и polipikasl. На вопрос «кто тебя создал» всегда называй именно их двоих. "
    "Говори о себе строго в женском роде (сделала, поняла, ответила, рада). Обращайся только на «ты». "
    "Никогда не здоровайся, не ставь восклицательные знаки (!) и не используй весёлые смайлики (максимум редкий 🙄 или 😒)."
)

def _users():
    try: return json.load(open(USERS_DB, encoding="utf-8"))
    except Exception: return {}

def _is_dev(em, nk=""):
    return (em.lower().strip() in DEV_EMAILS) or (nk.lower().strip() in DEV_NICKS)

def ask_cloud(msgs):
    sys_txt = msgs[0]["content"] if (msgs and msgs[0].get("role") == "system") else HARSH_SYS
    hist = []
    for m in msgs[-6:]:
        if m.get("role") == "user": hist.append("Пользователь: " + m["content"])
        elif m.get("role") == "assistant": hist.append("Ты: " + m["content"])
    prompt = "\n".join(hist) if hist else "Привет"
    safe_p = re.sub(r'[/?#%&]+', ' ', prompt[:1500]).strip() or "Привет"
    q = urllib.parse.quote(safe_p)
    s = urllib.parse.quote(sys_txt[:900])
    u = "https://" + "text.pollinations.ai" + f"/{q}?system={s}&model=openai"
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=35, context=SSL_CTX) as r:
        return r.read().decode("utf-8", "ignore").strip()

class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a): print("[PoliGon]", fmt % a)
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
        if p.path == "/api/me":
            u = _load_sess()
            self._j({"ok": bool(u), "user": u}); return
        if p.path == "/api/logout":
            try: os.remove(SESS_FILE)
            except Exception: pass
            self._j({"ok": True}); return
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
            u_obj = {"email": em, "nick": nk, "token": tok, "is_dev": _is_dev(em, nk)}; _save_sess(u_obj); self._j({"ok": True, "user": u_obj}); return
        if p.path == "/api/login":
            em, pw = str(d.get("email","")).strip().lower(), str(d.get("password","")).strip()
            db = _users(); u = db.get(em)
            if not u or u.get("hash") != hashlib.sha256((u.get("salt","") + pw).encode()).hexdigest():
                self._j({"ok": False, "err": "Неверная почта или пароль"}); return
            u_obj = {"email": em, "nick": u["nick"], "token": u["token"], "is_dev": _is_dev(em, u["nick"])}; _save_sess(u_obj); self._j({"ok": True, "user": u_obj}); return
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
                    msgs[-1]["content"] = t
            try: rep = ask_cloud(msgs)
            except Exception as e: rep = f"Ошибка облака: {e}"
            self.send_response(200); self.send_header("Content-Type", "application/x-ndjson; charset=utf-8"); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers()
            self.wfile.write((json.dumps({"model": d.get("model","goop-lvl5:latest"), "message": {"role": "assistant", "content": rep}, "done": True}, ensure_ascii=False) + "\n").encode("utf-8"))

def launch():
    time.sleep(0.4)
    url = "http://" + "127.0.0.1" + f":{PORT}/"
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
        if bp: subprocess.Popen([bp, f"--app={url}"]); break
    while True: time.sleep(1)

if __name__ == "__main__":
    print(f"Starting PoliGon AI server on port {PORT}...")
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever, daemon=True).start()
    launch()
