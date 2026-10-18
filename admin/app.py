"""หน้าเว็บจัดการอีเมลภายใน (docker-mailserver) — แก้ postfix-accounts.cf โดยตรง ไม่ใช้ docker socket"""
import hmac, os, re, secrets, tempfile, threading, time
from flask import Flask, abort, redirect, render_template_string, request, session, url_for
from passlib.hash import sha512_crypt

DOMAIN = os.environ["MAIL_DOMAIN"]
ADMIN_USER = os.environ["ADMIN_USER"]
ADMIN_PASS = os.environ["ADMIN_PASS"]
ACCOUNTS = "/config/postfix-accounts.cf"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,31}$")
lock = threading.Lock()

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                  SESSION_COOKIE_SECURE=True, PERMANENT_SESSION_LIFETIME=1800)

fails = []  # เวลาที่ล็อกอินพลาด (กันเดารหัส)

def read_accounts():
    out = {}
    try:
        for line in open(ACCOUNTS, encoding="utf-8"):
            line = line.strip()
            if line and "|" in line:
                email, h = line.split("|", 1)
                out[email] = h
    except FileNotFoundError:
        pass
    return out

def write_accounts(acc):
    fd, tmp = tempfile.mkstemp(dir="/config", prefix=".acc-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for email, h in sorted(acc.items()):
            f.write(f"{email}|{h}\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, ACCOUNTS)

def make_hash(pw):
    return "{SHA512-CRYPT}" + sha512_crypt.hash(pw)

def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]

def check_csrf():
    if not hmac.compare_digest(request.form.get("csrf", ""), session.get("csrf", "x")):
        abort(400)

def authed():
    return session.get("ok") is True

PAGE = """<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>จัดการเมลภายใน</title>
<style>body{font:15px system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;color:#222}
input,button{font:inherit;padding:.5rem .7rem;border:1px solid #bbb;border-radius:8px}button{background:#222;color:#fff;cursor:pointer}
table{width:100%;border-collapse:collapse;margin:1rem 0}td,th{border-bottom:1px solid #eee;padding:.5rem;text-align:left}
.msg{background:#eef7ee;border:1px solid #9c9;padding:.7rem;border-radius:8px;margin:1rem 0}.err{background:#fdeeee;border-color:#c99}
code{background:#f4f4f4;padding:.15rem .4rem;border-radius:5px}.row{display:flex;gap:.5rem;flex-wrap:wrap}.danger{background:#b00}</style>
<h2>จัดการเมลภายใน <small style="font-weight:400;color:#777">@{{domain}}</small></h2>
{% if msg %}<div class="msg {{ 'err' if err else '' }}">{{ msg|safe }}</div>{% endif %}
{% if not ok %}
<form method="post" action="{{ url_for('login') }}" class="row">
<input name="user" placeholder="ผู้ดูแล" autocomplete="username"><input name="password" type="password" placeholder="รหัสผ่าน" autocomplete="current-password">
<input type="hidden" name="csrf" value="{{csrf}}"><button>เข้าสู่ระบบ</button></form>
{% else %}
<form method="post" action="{{ url_for('create') }}" class="row">
<input name="name" placeholder="ชื่อ (เช่น somchai)" required pattern="[a-z0-9][a-z0-9._\\-]{1,31}"><span style="align-self:center">@{{domain}}</span>
<input name="password" placeholder="รหัสผ่าน (เว้นว่าง = สุ่มให้)"><input type="hidden" name="csrf" value="{{csrf}}"><button>สร้างบัญชี</button></form>
<table><tr><th>บัญชี</th><th></th></tr>
{% for e in accounts %}<tr><td>{{e}}</td><td>
<form method="post" action="{{ url_for('reset') }}" style="display:inline"><input type="hidden" name="csrf" value="{{csrf}}"><input type="hidden" name="email" value="{{e}}"><button>รีเซ็ตรหัส</button></form>
<form method="post" action="{{ url_for('delete') }}" style="display:inline" onsubmit="return confirm('ลบ {{e}} ?')"><input type="hidden" name="csrf" value="{{csrf}}"><input type="hidden" name="email" value="{{e}}"><button class="danger">ลบ</button></form>
</td></tr>{% else %}<tr><td colspan=2>ยังไม่มีบัญชี</td></tr>{% endfor %}</table>
<form method="post" action="{{ url_for('logout') }}"><input type="hidden" name="csrf" value="{{csrf}}"><button>ออกจากระบบ</button></form>
{% endif %}</html>"""

def render(msg=None, err=False):
    return render_template_string(PAGE, domain=DOMAIN, ok=authed(), csrf=csrf(), msg=msg, err=err,
                                  accounts=sorted(read_accounts()) if authed() else [])

@app.after_request
def headers(r):
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
    return r

@app.get("/")
def index():
    return render()

@app.post("/login")
def login():
    check_csrf()
    now = time.time()
    fails[:] = [t for t in fails if now - t < 300]
    if len(fails) >= 5:
        return render("ลองผิดหลายครั้ง รอ 5 นาทีแล้วลองใหม่", True), 429
    ok = hmac.compare_digest(request.form.get("user", ""), ADMIN_USER) & \
         hmac.compare_digest(request.form.get("password", ""), ADMIN_PASS)
    if not ok:
        fails.append(now)
        return render("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", True), 401
    session.clear(); session["ok"] = True; session.permanent = True
    return redirect(url_for("index"))

@app.post("/logout")
def logout():
    check_csrf(); session.clear()
    return redirect(url_for("index"))

def need_auth():
    if not authed():
        abort(401)
    check_csrf()

@app.post("/create")
def create():
    need_auth()
    name = request.form.get("name", "").strip().lower()
    if not NAME_RE.match(name):
        return render("ชื่อไม่ถูกต้อง (a-z 0-9 . _ - ยาว 2–32 ตัว ขึ้นต้นด้วยตัวอักษรหรือตัวเลข)", True), 400
    email = f"{name}@{DOMAIN}"
    pw = request.form.get("password", "").strip() or secrets.token_urlsafe(14)
    if len(pw) < 10:
        return render("รหัสผ่านต้องยาวอย่างน้อย 10 ตัวอักษร", True), 400
    with lock:
        acc = read_accounts()
        if email in acc:
            return render(f"มีบัญชี <code>{email}</code> อยู่แล้ว", True), 409
        acc[email] = make_hash(pw)
        write_accounts(acc)
    return render(f"สร้างแล้ว: <code>{email}</code><br>รหัสผ่าน: <code>{pw}</code><br><b>จดไว้เดี๋ยวนี้ จะไม่แสดงอีก</b>")

@app.post("/reset")
def reset():
    need_auth()
    email = request.form.get("email", "")
    pw = secrets.token_urlsafe(14)
    with lock:
        acc = read_accounts()
        if email not in acc:
            abort(404)
        acc[email] = make_hash(pw)
        write_accounts(acc)
    return render(f"รีเซ็ต <code>{email}</code><br>รหัสผ่านใหม่: <code>{pw}</code><br><b>จดไว้เดี๋ยวนี้ จะไม่แสดงอีก</b>")

@app.post("/delete")
def delete():
    need_auth()
    email = request.form.get("email", "")
    with lock:
        acc = read_accounts()
        if email not in acc:
            abort(404)
        del acc[email]
        write_accounts(acc)
    return render(f"ลบ <code>{email}</code> แล้ว (ข้อความเก่าในกล่องยังอยู่ในดิสก์)")
