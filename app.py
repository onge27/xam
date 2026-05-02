"""
========================================================
  ONLINE EXAMINATION SYSTEM - Single File Flask App
  Tech: Python Flask, SQLite, bcrypt, SMTP (Gmail)
========================================================

SETUP INSTRUCTIONS:
1. Install dependencies:
   pip install flask bcrypt

2. Configure Gmail SMTP below (use App Password, not real password):
   - Go to Google Account > Security > 2-Step Verification > App Passwords
   - Generate a new App Password for "Mail"
   - Paste it in MAIL_PASSWORD below

3. Run:
   python app.py

4. Visit: http://localhost:5000
   Admin login: admin@admin.com / admin123
"""

from flask import (Flask, request, session, redirect, url_for,
                   jsonify, make_response)
import sqlite3, bcrypt, smtplib, random, string, json, os, io
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from functools import wraps

# ─────────────────────────────────────────────
#  CONFIGURATION  (edit these)
# ─────────────────────────────────────────────
MAIL_USERNAME = "rheasusonhidalgo@gmail.com"   # Your Gmail address
MAIL_PASSWORD = "kdfiuhtowplgbhqy"           # Gmail App Password
MAIL_FROM_NAME = "ExamSys"
SECRET_KEY = "changeme_super_secret_key_2025"
DB_PATH = "examdb.sqlite"

# ─────────────────────────────────────────────
#  APP INIT
# ─────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = SECRET_KEY


# ─────────────────────────────────────────────
#  DATABASE
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            is_verified INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            teacher_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            timer_minutes INTEGER DEFAULT 60,
            passing_score REAL DEFAULT 60.0,
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY(course_id) REFERENCES courses(id),
            FOREIGN KEY(teacher_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            question_text TEXT NOT NULL,
            type TEXT NOT NULL,
            choices TEXT,
            correct_answer TEXT,
            points REAL DEFAULT 1.0,
            FOREIGN KEY(exam_id) REFERENCES exams(id)
        );
        CREATE TABLE IF NOT EXISTS student_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            exam_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            answer TEXT,
            is_correct INTEGER DEFAULT 0,
            FOREIGN KEY(student_id) REFERENCES users(id),
            FOREIGN KEY(exam_id) REFERENCES exams(id),
            FOREIGN KEY(question_id) REFERENCES questions(id)
        );
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            exam_id INTEGER NOT NULL,
            score REAL DEFAULT 0,
            percentage REAL DEFAULT 0,
            submitted_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES users(id),
            FOREIGN KEY(exam_id) REFERENCES exams(id)
        );
        CREATE TABLE IF NOT EXISTS verification_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            email TEXT NOT NULL,
            code TEXT NOT NULL,
            type TEXT NOT NULL,
            attempts INTEGER DEFAULT 0,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS essay_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            answer_id INTEGER NOT NULL,
            teacher_id INTEGER NOT NULL,
            points_given REAL DEFAULT 0,
            feedback TEXT,
            reviewed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(answer_id) REFERENCES student_answers(id)
        );
    """)
    # Seed admin
    cur = db.execute("SELECT id FROM users WHERE email='admin@admin.com'")
    if not cur.fetchone():
        hashed = bcrypt.hashpw(b"admin123", bcrypt.gensalt()).decode()
        db.execute("INSERT INTO users (name,email,password,role,is_verified) VALUES (?,?,?,?,?)",
                   ("Admin", "admin@admin.com", hashed, "admin", 1))
    db.commit()
    db.close()


# ─────────────────────────────────────────────
#  EMAIL HELPER
# ─────────────────────────────────────────────
# ─────────────────────────────────────────────
# EMAIL CONFIGURATION (Optional Feature)
# ─────────────────────────────────────────────


 

EMAIL_ENABLED = True  # ENABLE EMAIL SENDING

GMAIL_USER = "rheasusonhidalgo@gmail.com"
GMAIL_APP_PASSWORD = "kdfiuhtowplgbhqy"  # REMOVE SPACES

def send_email(to_email, subject, body):
    """Send email if feature is enabled."""
    
    if not EMAIL_ENABLED:
        print(f"[EMAIL DISABLED] Would have sent to {to_email}: {subject}")
        return False

    try:
        import smtplib
        from email.mime.text import MIMEText

        msg = MIMEText(body, 'html')
        msg['Subject'] = subject
        msg['From'] = GMAIL_USER
        msg['To'] = to_email

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()

        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_USER, to_email, msg.as_string())

        server.quit()

        print("[EMAIL SENT SUCCESSFULLY]")
        return True

    except Exception as e:
        print("[EMAIL ERROR]", str(e))
        return False

def email_template(title, code, message):
    return f"""
    <div style="font-family:'Segoe UI',sans-serif;max-width:480px;margin:auto;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.1)">
      <div style="background:#c0392b;padding:28px 32px">
        <h1 style="color:#fff;margin:0;font-size:22px;letter-spacing:1px">ExamSys</h1>
      </div>
      <div style="padding:32px">
        <h2 style="color:#1a1a2e;margin:0 0 8px">{title}</h2>
        <p style="color:#555;margin:0 0 24px">{message}</p>
        <div style="background:#f5f5f5;border-radius:8px;padding:20px;text-align:center">
          <span style="font-size:38px;font-weight:700;letter-spacing:10px;color:#c0392b">{code}</span>
        </div>
        <p style="color:#888;font-size:13px;margin:20px 0 0">This code expires in <strong>10 minutes</strong>. Do not share it with anyone.</p>
      </div>
      <div style="background:#f9f9f9;padding:16px 32px;text-align:center">
        <p style="color:#bbb;font-size:12px;margin:0">© 2025 ExamSys · Online Examination System</p>
      </div>
    </div>"""

def generate_code():
    return ''.join(random.choices(string.digits, k=6))

def store_code(db, user_id, email, code, code_type):
    expires = (datetime.now() + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    db.execute("DELETE FROM verification_codes WHERE email=? AND type=?", (email, code_type))
    db.execute("INSERT INTO verification_codes (user_id,email,code,type,expires_at) VALUES (?,?,?,?,?)",
               (user_id, email, code, code_type, expires))
    db.commit()


# ─────────────────────────────────────────────
#  AUTH DECORATORS
# ─────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login_page"))
        return f(*args, **kwargs)
    return decorated

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login_page"))
            if session.get("role") not in roles:
                return jsonify({"error": "Unauthorized"}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


# ─────────────────────────────────────────────
#  HTML RENDERER HELPER
# ─────────────────────────────────────────────
def render(html_content, title="ExamSys"):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · ExamSys</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,400&display=swap" rel="stylesheet">
<style>
:root{{
  --red:#c0392b;--red-dark:#922b21;--red-light:#e74c3c;
  --bg:#f0f2f5;--sidebar:#1a1a2e;--sidebar-w:240px;
  --card:#fff;--border:#e8e8ec;--text:#1a1a2e;--muted:#6b7280;
  --success:#27ae60;--warning:#f39c12;--info:#2980b9;
  --radius:12px;--shadow:0 2px 16px rgba(0,0,0,.08);
}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'DM Sans',sans-serif;background:var(--bg);color:var(--text);min-height:100vh}}
h1,h2,h3,h4{{font-family:'Syne',sans-serif}}
a{{color:inherit;text-decoration:none}}
button,input,select,textarea{{font-family:inherit}}

/* SIDEBAR */
.layout{{display:flex;min-height:100vh}}
.sidebar{{width:var(--sidebar-w);background:var(--sidebar);position:fixed;top:0;left:0;height:100vh;display:flex;flex-direction:column;z-index:100;transition:.3s}}
.sidebar-logo{{padding:24px 20px 20px;border-bottom:1px solid rgba(255,255,255,.08)}}
.sidebar-logo .brand{{display:flex;align-items:center;gap:10px}}
.sidebar-logo .brand-icon{{width:36px;height:36px;background:var(--red);border-radius:8px;display:flex;align-items:center;justify-content:center;font-family:'Syne',sans-serif;font-weight:800;font-size:16px;color:#fff}}
.sidebar-logo .brand-name{{font-family:'Syne',sans-serif;font-weight:700;font-size:18px;color:#fff}}
.sidebar-logo .brand-sub{{font-size:11px;color:rgba(255,255,255,.4);letter-spacing:.5px}}
.sidebar-nav{{flex:1;padding:16px 0;overflow-y:auto}}
.nav-section{{padding:8px 16px 4px;font-size:10px;letter-spacing:1.5px;color:rgba(255,255,255,.3);text-transform:uppercase;font-weight:600}}
.nav-item{{display:flex;align-items:center;gap:12px;padding:10px 20px;color:rgba(255,255,255,.6);font-size:14px;cursor:pointer;transition:.2s;border-left:3px solid transparent}}
.nav-item:hover{{color:#fff;background:rgba(255,255,255,.05)}}
.nav-item.active{{color:#fff;background:rgba(192,57,43,.15);border-left-color:var(--red)}}
.nav-item svg{{width:18px;height:18px;flex-shrink:0}}
.sidebar-footer{{padding:16px 20px;border-top:1px solid rgba(255,255,255,.08)}}
.user-pill{{display:flex;align-items:center;gap:10px}}
.user-avatar{{width:34px;height:34px;background:var(--red);border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:14px;color:#fff;flex-shrink:0}}
.user-info .name{{font-size:13px;font-weight:500;color:#fff}}
.user-info .role{{font-size:11px;color:rgba(255,255,255,.4);text-transform:capitalize}}
.logout-btn{{margin-top:10px;width:100%;padding:8px;background:rgba(192,57,43,.2);border:1px solid rgba(192,57,43,.3);color:var(--red-light);border-radius:8px;cursor:pointer;font-size:13px;transition:.2s}}
.logout-btn:hover{{background:var(--red);color:#fff}}

/* MAIN */
.main{{margin-left:var(--sidebar-w);flex:1;padding:28px;animation:fadeIn .4s ease}}
.topbar{{display:flex;align-items:center;justify-content:space-between;margin-bottom:28px}}
.page-title{{font-size:26px;font-weight:800;color:var(--text)}}
.page-sub{{font-size:14px;color:var(--muted);margin-top:2px}}

/* CARDS */
.card{{background:var(--card);border-radius:var(--radius);box-shadow:var(--shadow);padding:24px}}
.card-header{{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px}}
.card-title{{font-size:16px;font-weight:700}}
.grid{{display:grid;gap:20px}}
.grid-2{{grid-template-columns:repeat(2,1fr)}}
.grid-3{{grid-template-columns:repeat(3,1fr)}}
.grid-4{{grid-template-columns:repeat(4,1fr)}}

/* STAT CARDS */
.stat-card{{background:var(--card);border-radius:var(--radius);padding:20px;box-shadow:var(--shadow);display:flex;align-items:center;gap:16px;animation:slideUp .4s ease both}}
.stat-icon{{width:48px;height:48px;border-radius:10px;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.stat-icon svg{{width:24px;height:24px;color:#fff}}
.stat-label{{font-size:12px;color:var(--muted);font-weight:500;margin-bottom:4px}}
.stat-value{{font-size:28px;font-weight:800;font-family:'Syne',sans-serif}}

/* FORMS */
.form-group{{margin-bottom:16px}}
.form-label{{display:block;font-size:13px;font-weight:600;color:var(--text);margin-bottom:6px}}
.form-input{{width:100%;padding:10px 14px;border:1.5px solid var(--border);border-radius:8px;font-size:14px;transition:.2s;background:#fff;color:var(--text)}}
.form-input:focus{{outline:none;border-color:var(--red);box-shadow:0 0 0 3px rgba(192,57,43,.1)}}
.form-select{{appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23666' stroke-width='2'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 12px center}}
textarea.form-input{{resize:vertical;min-height:80px}}

/* BUTTONS */
.btn{{display:inline-flex;align-items:center;gap:8px;padding:10px 20px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer;border:none;transition:.2s;font-family:inherit}}
.btn-primary{{background:var(--red);color:#fff}}
.btn-primary:hover{{background:var(--red-dark);transform:translateY(-1px)}}
.btn-secondary{{background:#f0f2f5;color:var(--text)}}
.btn-secondary:hover{{background:#e4e6ea}}
.btn-success{{background:var(--success);color:#fff}}
.btn-warning{{background:var(--warning);color:#fff}}
.btn-danger{{background:#e74c3c;color:#fff}}
.btn-danger:hover{{background:#c0392b}}
.btn-sm{{padding:6px 14px;font-size:12px}}
.btn-icon{{padding:8px;border-radius:8px}}

/* TABLE */
.table-wrap{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;font-size:14px}}
th{{text-align:left;padding:10px 14px;font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:var(--muted);border-bottom:2px solid var(--border);font-weight:700}}
td{{padding:12px 14px;border-bottom:1px solid var(--border);vertical-align:middle}}
tr:hover td{{background:#fafafa}}
.badge{{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px}}
.badge-red{{background:rgba(192,57,43,.12);color:var(--red)}}
.badge-green{{background:rgba(39,174,96,.12);color:var(--success)}}
.badge-blue{{background:rgba(41,128,185,.12);color:var(--info)}}
.badge-orange{{background:rgba(243,156,18,.12);color:var(--warning)}}

/* ALERTS */
.alert{{padding:12px 16px;border-radius:8px;font-size:14px;margin-bottom:16px;display:flex;align-items:center;gap:8px}}
.alert-error{{background:rgba(192,57,43,.08);border:1px solid rgba(192,57,43,.2);color:var(--red)}}
.alert-success{{background:rgba(39,174,96,.08);border:1px solid rgba(39,174,96,.2);color:var(--success)}}
.alert-info{{background:rgba(41,128,185,.08);border:1px solid rgba(41,128,185,.2);color:var(--info)}}

/* AUTH PAGES */
.auth-bg{{min-height:100vh;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#1a1a2e 0%,#2d1a1a 50%,#1a1a2e 100%);padding:20px;position:relative;overflow:hidden}}
.auth-bg::before{{content:'';position:absolute;inset:0;background:radial-gradient(circle at 20% 50%,rgba(192,57,43,.15) 0%,transparent 60%),radial-gradient(circle at 80% 20%,rgba(192,57,43,.1) 0%,transparent 50%);pointer-events:none}}
.auth-card{{background:#fff;border-radius:20px;padding:40px;width:100%;max-width:420px;box-shadow:0 24px 80px rgba(0,0,0,.4);animation:slideUp .5s ease;position:relative}}
.auth-logo{{text-align:center;margin-bottom:28px}}
.auth-logo .logo-icon{{width:56px;height:56px;background:var(--red);border-radius:14px;display:inline-flex;align-items:center;justify-content:center;font-family:'Syne',sans-serif;font-weight:800;font-size:24px;color:#fff;margin-bottom:12px}}
.auth-logo h1{{font-size:22px;font-weight:800;color:var(--text)}}
.auth-logo p{{font-size:13px;color:var(--muted);margin-top:4px}}
.auth-divider{{text-align:center;margin:16px 0;color:var(--muted);font-size:13px;position:relative}}
.auth-divider::before{{content:'';position:absolute;left:0;top:50%;width:42%;height:1px;background:var(--border)}}
.auth-divider::after{{content:'';position:absolute;right:0;top:50%;width:42%;height:1px;background:var(--border)}}

/* MODAL */
.modal-overlay{{display:none;position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:1000;align-items:center;justify-content:center;padding:20px;backdrop-filter:blur(4px)}}
.modal-overlay.open{{display:flex}}
.modal{{background:#fff;border-radius:16px;padding:28px;width:100%;max-width:500px;max-height:90vh;overflow-y:auto;animation:slideUp .3s ease}}
.modal-header{{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px}}
.modal-title{{font-size:18px;font-weight:700}}
.modal-close{{width:32px;height:32px;border-radius:8px;border:none;background:#f0f2f5;cursor:pointer;display:flex;align-items:center;justify-content:center;font-size:18px}}

/* PROGRESS */
.progress{{height:8px;background:var(--border);border-radius:99px;overflow:hidden}}
.progress-bar{{height:100%;background:var(--red);border-radius:99px;transition:width .3s}}

/* TIMER */
.timer-display{{font-family:'Syne',sans-serif;font-size:28px;font-weight:800;color:var(--red);text-align:center;padding:12px;background:rgba(192,57,43,.08);border-radius:10px;margin-bottom:16px}}
.timer-display.warning{{animation:pulse 1s infinite;color:#e74c3c}}

/* MISC */
.empty-state{{text-align:center;padding:48px 20px;color:var(--muted)}}
.empty-icon{{font-size:48px;margin-bottom:12px}}
.flex{{display:flex}}.flex-1{{flex:1}}.items-center{{align-items:center}}.justify-between{{justify-content:space-between}}.gap-8{{gap:8px}}.gap-12{{gap:12px}}.gap-16{{gap:16px}}.mt-8{{margin-top:8px}}.mt-16{{margin-top:16px}}.mt-20{{margin-top:20px}}.mb-16{{margin-bottom:16px}}.text-center{{text-align:center}}.text-sm{{font-size:13px}}.text-muted{{color:var(--muted)}}.font-bold{{font-weight:700}}.w-full{{width:100%}}

/* EXAM TAKING */
.question-card{{background:#fff;border-radius:var(--radius);padding:24px;box-shadow:var(--shadow);margin-bottom:16px}}
.question-num{{font-size:12px;font-weight:700;color:var(--red);text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px}}
.question-text{{font-size:16px;font-weight:500;line-height:1.6;margin-bottom:20px}}
.choice-item{{display:flex;align-items:flex-start;gap:12px;padding:12px 14px;border:1.5px solid var(--border);border-radius:8px;margin-bottom:8px;cursor:pointer;transition:.2s}}
.choice-item:hover{{border-color:var(--red);background:rgba(192,57,43,.04)}}
.choice-item.selected{{border-color:var(--red);background:rgba(192,57,43,.08)}}
.choice-letter{{width:26px;height:26px;border-radius:6px;background:var(--border);display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;flex-shrink:0;transition:.2s}}
.choice-item.selected .choice-letter{{background:var(--red);color:#fff}}

/* QUESTION NAV */
.q-nav{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px}}
.q-dot{{width:32px;height:32px;border-radius:6px;border:1.5px solid var(--border);display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;cursor:pointer;transition:.2s}}
.q-dot:hover{{border-color:var(--red)}}
.q-dot.answered{{background:var(--red);color:#fff;border-color:var(--red)}}
.q-dot.current{{border-color:var(--red);color:var(--red)}}

/* ANIMATIONS */
@keyframes fadeIn{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes slideUp{{from{{opacity:0;transform:translateY(20px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.6}}}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}

/* RESPONSIVE */
@media(max-width:768px){{
  .sidebar{{transform:translateX(-100%)}}.sidebar.open{{transform:translateX(0)}}
  .main{{margin-left:0;padding:16px}}.grid-2,.grid-3,.grid-4{{grid-template-columns:1fr}}
  .hamburger{{display:flex}}
}}
.hamburger{{display:none;position:fixed;top:16px;left:16px;z-index:200;width:40px;height:40px;background:var(--sidebar);border-radius:8px;align-items:center;justify-content:center;cursor:pointer;border:none;color:#fff;font-size:20px}}
</style>
</head>
<body>
{html_content}
<script>
function logout(){{
  fetch('/api/logout',{{method:'POST'}}).then(()=>location.href='/login');
}}
function openModal(id){{document.getElementById(id).classList.add('open')}}
function closeModal(id){{document.getElementById(id).classList.remove('open')}}
function showAlert(msg,type='error'){{
  const a=document.createElement('div');
  a.className='alert alert-'+type;
  a.innerHTML=`<span>${{msg}}</span>`;
  document.querySelector('.alert-zone')?.prepend(a);
  setTimeout(()=>a.remove(),4000);
}}
// Hamburger
const hamburger=document.querySelector('.hamburger');
const sidebar=document.querySelector('.sidebar');
if(hamburger)hamburger.onclick=()=>sidebar.classList.toggle('open');
</script>
</body>
</html>"""


# ─────────────────────────────────────────────
#  AUTH ROUTES
# ─────────────────────────────────────────────
@app.route("/")
def index():
    if "user_id" in session:
        role = session.get("role")
        if role == "admin": return redirect(url_for("admin_dashboard"))
        if role == "teacher": return redirect(url_for("teacher_dashboard"))
        if role == "student": return redirect(url_for("student_dashboard"))
    return redirect(url_for("login_page"))

@app.route("/login")
def login_page():
    if "user_id" in session:
        return redirect(url_for("index"))
    
    # Naggamit kita og r""" (raw string) para dili mo-error ang Python sa Render
    return render(r"""
<div class="auth-bg">
  <div class="auth-card">
    <div class="auth-logo">
      <div class="logo-icon">E</div>
      <h1>ExamSys</h1>
      <p>Online Examination System</p>
    </div>
    <div class="alert-zone"></div>
    <div class="form-group">
      <label class="form-label">Email Address</label>
      <input type="email" id="email" class="form-input" placeholder="you@example.com">
    </div>
    <div class="form-group">
      <label class="form-label">Password</label>
      <input type="password" id="password" class="form-input" placeholder="••••••••">
    </div>
    <div style="text-align:right;margin-bottom:16px">
      <a href="/forgot-password" style="font-size:13px;color:var(--red);font-weight:500">Forgot Password?</a>
    </div>
    <button class="btn btn-primary w-full" onclick="doLogin()" style="justify-content:center">Sign In</button>
    <div class="auth-divider" style="margin:20px 0">or</div>
    <a href="/register" class="btn btn-secondary w-full" style="justify-content:center">Create Account</a>
  </div>
</div>

<script>
function doLogin(){
  const email = document.getElementById('email').value.trim();
  const pass = document.getElementById('password').value;
  const btn = document.querySelector('button[onclick="doLogin()"]');

  if(!email || !pass){
    showAlert('Please fill in all fields.');
    return;
  }

  // Loading state
  btn.disabled = true;
  btn.innerText = 'Signing in...';

  fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password: pass })
  })
  .then(r => r.json())
  .then(d => {
    if(d.success){
      // Success: verified user, go to dashboard
      location.href = d.redirect || '/';
    } else if (d.error && d.error.toLowerCase().includes('verify')) {
      // Importante: Redirect sa /verify kon wala pa ma-verify ang email
      showAlert('Email verification required. Redirecting...', 'info');
      setTimeout(() => {
        location.href = '/verify?email=' + encodeURIComponent(email) + '&type=login';
      }, 1500);
    } else {
      // Sayop ang password o user wala makit-an
      showAlert(d.error || 'Login failed.');
      btn.disabled = false;
      btn.innerText = 'Sign In';
    }
  })
  .catch(err => {
    console.error('Login Error:', err);
    showAlert('Server connection error. Please try again.');
    btn.disabled = false;
    btn.innerText = 'Sign In';
  });
}

// Mo-login kon pisliton ang Enter
document.querySelectorAll('.form-input').forEach(i => {
  i.addEventListener('keydown', e => {
    if(e.key === 'Enter') doLogin();
  });
});
</script>
""", "Login")
 

@app.route("/register")
def register_page():
    # Gidugangan og r sa sugod para malikayan ang backslash error sa Python
    return render(r"""
<div class="auth-bg">
  <div class="auth-card" style="max-width:460px">
    <div class="auth-logo">
      <div class="logo-icon">E</div>
      <h1>Create Account</h1>
      <p>Join ExamSys today</p>
    </div>
    <div class="alert-zone"></div>
    <div class="form-group">
      <label class="form-label">Full Name</label>
      <input type="text" id="name" class="form-input" placeholder="Your full name">
    </div>
    <div class="form-group">
      <label class="form-label">Email Address</label>
      <input type="email" id="email" class="form-input" placeholder="you@example.com">
    </div>
    <div class="form-group">
      <label class="form-label">Role</label>
      <select id="role" class="form-input form-select">
        <option value="student">Student</option>
        <option value="teacher">Teacher</option>
      </select>
    </div>
    <div class="form-group">
      <label class="form-label">Password</label>
      <input type="password" id="password" class="form-input" placeholder="Min. 6 characters">
    </div>
    <div class="form-group">
      <label class="form-label">Confirm Password</label>
      <input type="password" id="confirm" class="form-input" placeholder="Repeat password">
    </div>
    <button class="btn btn-primary w-full" onclick="doRegister()" style="justify-content:center">Create Account</button>
    <p class="text-center text-sm text-muted mt-16">Already have an account? <a href="/login" style="color:var(--red);font-weight:600">Sign In</a></p>
  </div>
</div>

<script>
function doRegister(){
  const name = document.getElementById('name').value.trim();
  const email = document.getElementById('email').value.trim();
  const role = document.getElementById('role').value;
  const pass = document.getElementById('password').value;
  const conf = document.getElementById('confirm').value;
  const btn = document.querySelector('button[onclick="doRegister()"]');

  // 1. Basic Validation
  if(!name || !email || !pass || !conf){
    showAlert('Please fill in all fields.');
    return;
  }
  if(pass.length < 6){
    showAlert('Password must be at least 6 characters.');
    return;
  }
  if(pass !== conf){
    showAlert('Passwords do not match.');
    return;
  }

  // 2. Updated Email Regex (Fixed for Python 3.12 Compatibility)
  // Gigamit nato ang \\s imbes nga \s ra para dili mag-error ang Python string
  const emailRegex = /^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/;
  if(!emailRegex.test(email)){
    showAlert('Invalid email format.');
    return;
  }

  // 3. Disable button to prevent multiple clicks
  btn.disabled = true;
  btn.innerText = 'Processing...';

  // 4. API Call
  fetch('/api/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, role, password: pass })
  })
  .then(r => r.json())
  .then(d => {
    if(d.success){
      showAlert('Registration successful! Redirecting...', 'success');
      setTimeout(() => location.href = '/login', 1500);
    } else {
      showAlert(d.error || 'Registration failed.');
      btn.disabled = false;
      btn.innerText = 'Create Account';
    }
  })
  .catch(err => {
    showAlert('Server error. Please try again later.');
    btn.disabled = false;
    btn.innerText = 'Create Account';
  });
}
</script>
""", "Register")

@app.route("/verify")
def verify_page():
    email = request.args.get("email", "")
    vtype = request.args.get("type", "login")
    
    # Naggamit kita og r""" ug .format() para dili mag-error ang JavaScript braces {}
    return render(r"""
<div class="auth-bg">
  <div class="auth-card">
    <div class="auth-logo">
      <div class="logo-icon">✉</div>
      <h1>Verify Your Email</h1>
      <p>We sent a 6-digit code to <strong>{email_val}</strong></p>
    </div>
    <div class="alert-zone"></div>
    <div class="form-group">
      <label class="form-label">Verification Code</label>
      <input type="text" id="code" class="form-input" placeholder="Enter 6-digit code" maxlength="6" style="font-size:24px;letter-spacing:8px;text-align:center">
    </div>
    <button class="btn btn-primary w-full" onclick="doVerify()" style="justify-content:center">Verify & Continue</button>
    <button class="btn btn-secondary w-full mt-8" onclick="resendCode()" style="justify-content:center">Resend Code</button>
    <p class="text-center text-sm text-muted mt-16"><a href="/login" style="color:var(--red)">← Back to Login</a></p>
  </div>
</div>
<script>
// Gigamit ang {email_val} ug {type_val} gikan sa .format() sa Python
const EMAIL = "{email_val}", VTYPE = "{type_val}";

function doVerify(){
  const code = document.getElementById('code').value.trim();
  if(code.length !== 6){ showAlert('Enter the 6-digit code.'); return; }
  
  fetch('/api/verify', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMAIL, code: code, type: VTYPE })
  })
  .then(r => r.json())
  .then(d => {
    if(d.success){
      showAlert('Email verified successfully!', 'success');
      setTimeout(() => location.href = d.redirect || '/', 1200);
    } else {
      showAlert(d.error || 'Verification failed.');
    }
  });
}

function resendCode(){
  fetch('/api/resend-code', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: EMAIL, type: VTYPE })
  })
  .then(r => r.json())
  .then(d => {
    if(d.success) showAlert('New code sent to your email.', 'info');
    else showAlert(d.error || 'Failed to resend.');
  });
}

document.getElementById('code').addEventListener('keydown', e => e.key === 'Enter' && doVerify());
</script>
""".format(email_val=email, type_val=vtype), "Verify") # KINI ANG MU-INSERT SA DATA

@app.route("/forgot-password")
def forgot_page():
    step = request.args.get("step", "1")
    email = request.args.get("email", "")
    
    if step == "1":
        # Step 1: Input Email (Safe ra ang r""" diri)
        return render(r"""
<div class="auth-bg">
  <div class="auth-card">
    <div class="auth-logo">
      <div class="logo-icon">🔑</div>
      <h1>Forgot Password</h1>
      <p>Enter your email to receive a reset code</p>
    </div>
    <div class="alert-zone"></div>
    <div class="form-group">
      <label class="form-label">Email Address</label>
      <input type="email" id="email" class="form-input" placeholder="you@example.com">
    </div>
    <button class="btn btn-primary w-full" id="sendBtn" onclick="sendReset()" style="justify-content:center">Send Reset Code</button>
    <p class="text-center text-sm text-muted mt-16"><a href="/login" style="color:var(--red)">← Back to Login</a></p>
  </div>
</div>
<script>
function sendReset(){
  const email = document.getElementById('email').value.trim();
  const btn = document.getElementById('sendBtn');
  if(!email){ showAlert('Please enter your email.'); return; }
  
  btn.disabled = true;
  btn.innerText = 'Sending...';

  fetch('/api/forgot-password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email })
  })
  .then(r => r.json())
  .then(d => {
    if(d.success) {
      location.href = '/forgot-password?step=2&email=' + encodeURIComponent(email);
    } else {
      showAlert(d.error || 'Failed to send code.');
      btn.disabled = false;
      btn.innerText = 'Send Reset Code';
    }
  })
  .catch(() => {
    showAlert('Server error.');
    btn.disabled = false;
  });
}
</script>
""", "Forgot Password")

    elif step == "2":
        # Step 2: Resetting (Gigamitan og r""" ug .format() para sa JS safety)
        return render(r"""
<div class="auth-bg">
  <div class="auth-card">
    <div class="auth-logo">
      <div class="logo-icon">🔑</div>
      <h1>Enter Reset Code</h1>
      <p>Code sent to <strong>{email_val}</strong></p>
    </div>
    <div class="alert-zone"></div>
    <div class="form-group">
      <label class="form-label">Reset Code</label>
      <input type="text" id="code" class="form-input" placeholder="6-digit code" maxlength="6" style="font-size:24px;letter-spacing:8px;text-align:center">
    </div>
    <div class="form-group">
      <label class="form-label">New Password</label>
      <input type="password" id="newpass" class="form-input" placeholder="Min. 6 characters">
    </div>
    <div class="form-group">
      <label class="form-label">Confirm New Password</label>
      <input type="password" id="confirm" class="form-input" placeholder="Repeat new password">
    </div>
    <button class="btn btn-primary w-full" id="resetBtn" onclick="doReset()" style="justify-content:center">Reset Password</button>
    <p class="text-center text-sm text-muted mt-16"><a href="/login" style="color:var(--red)">← Back to Login</a></p>
  </div>
</div>
<script>
const RESET_EMAIL = "{email_val}";

function doReset(){
  const code = document.getElementById('code').value.trim();
  const newpass = document.getElementById('newpass').value;
  const confirm = document.getElementById('confirm').value;
  const btn = document.getElementById('resetBtn');

  if(!code || !newpass || !confirm){ showAlert('Fill in all fields.'); return; }
  if(newpass.length < 6){ showAlert('Password must be at least 6 characters.'); return; }
  if(newpass !== confirm){ showAlert('Passwords do not match.'); return; }

  btn.disabled = true;
  btn.innerText = 'Resetting...';

  fetch('/api/reset-password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: RESET_EMAIL, code: code, new_password: newpass })
  })
  .then(r => r.json())
  .then(d => {
    if(d.success){
      showAlert('Password reset successfully!', 'success');
      setTimeout(() => location.href = '/login', 1500);
    } else {
      showAlert(d.error || 'Reset failed.');
      btn.disabled = false;
      btn.innerText = 'Reset Password';
    }
  })
  .catch(() => {
    showAlert('Server error.');
    btn.disabled = false;
  });
}
</script>
""".format(email_val=email), "Reset Password")


# ─────────────────────────────────────────────
#  API - AUTH
# ─────────────────────────────────────────────
@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.json
    name = (data.get("name","")).strip()
    email = (data.get("email","")).strip().lower()
    password = data.get("password","")
    role = data.get("role","student")
    if not all([name, email, password]):
        return jsonify({"error":"All fields are required."})
    if role not in ["student","teacher"]:
        return jsonify({"error":"Invalid role."})
    db = get_db()
    try:
        if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            return jsonify({"error":"Email already exists."})
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        db.execute("INSERT INTO users (name,email,password,role) VALUES (?,?,?,?)",
                   (name, email, hashed, role))
        db.commit()
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":f"Registration error: {str(e)}"})
    finally:
        db.close()

@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.json
    email = (data.get("email","")).strip().lower()
    password = data.get("password","")
    db = get_db()
    try:
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user:
            return jsonify({"error":"No account found with this email."})
        if not bcrypt.checkpw(password.encode(), user["password"].encode()):
            return jsonify({"error":"Incorrect password."})
        # Admin direct login
        if user["role"] == "admin":
            session["user_id"] = user["id"]
            session["role"] = "admin"
            session["name"] = user["name"]
            return jsonify({"success":True, "redirect":"/admin"})
        # Teacher/Student - send verification code
        code = generate_code()
        store_code(db, user["id"], email, code, "login")
        sent = send_email(email, "ExamSys Login Verification",
                          email_template("Login Verification Code", code,
                                         "Use this code to complete your login. It expires in 10 minutes."))
        if not sent:
            # Allow login without email in dev mode
            store_code(db, user["id"], email, code, "login")
            print(f"[DEV] Verification code for {email}: {code}")
        # Store pending user in session
        session["pending_user_id"] = user["id"]
        session["pending_role"] = user["role"]
        session["pending_name"] = user["name"]
        return jsonify({"success":True, "redirect":f"/verify?email={email}&type=login"})
    except Exception as e:
        return jsonify({"error":f"Login error: {str(e)}"})
    finally:
        db.close()

@app.route("/api/verify", methods=["POST"])
def api_verify():
    data = request.json
    email = data.get("email","").strip().lower()
    code = data.get("code","").strip()
    vtype = data.get("type","login")
    db = get_db()
    try:
        rec = db.execute(
            "SELECT * FROM verification_codes WHERE email=? AND type=? ORDER BY id DESC LIMIT 1",
            (email, vtype)).fetchone()
        if not rec:
            return jsonify({"error":"No verification code found. Please request a new one."})
        # Check attempts
        if rec["attempts"] >= 5:
            return jsonify({"error":"Too many attempts. Please request a new code."})
        # Update attempts
        db.execute("UPDATE verification_codes SET attempts=attempts+1 WHERE id=?", (rec["id"],))
        db.commit()
        # Check expiry
        expires = datetime.strptime(rec["expires_at"], "%Y-%m-%d %H:%M:%S")
        if datetime.now() > expires:
            return jsonify({"error":"Code has expired. Please request a new one."})
        if rec["code"] != code:
            return jsonify({"error":"Invalid code. Please try again."})

        # --- CODE IS VALID ---
        
        # 1. I-update ang user status sa database (IMPORTANT!)
        db.execute("UPDATE users SET is_verified = 1 WHERE email = ?", (email,))
        
        # 2. Delete ang gigamit nga code
        db.execute("DELETE FROM verification_codes WHERE id=?", (rec["id"],))
        db.commit()

        if vtype == "login" or vtype == "register":
            uid = session.get("pending_user_id")
            role = session.get("pending_role")
            name = session.get("pending_name")

            if not uid:
                # Kon nawala ang session (pananglitan nag-refresh), kuhaon balik sa DB
                user_info = db.execute("SELECT id, role, name FROM users WHERE email=?", (email,)).fetchone()
                if user_info:
                    uid, role, name = user_info["id"], user_info["role"], user_info["name"]
                else:
                    return jsonify({"error":"Session expired. Please login again."})

            session.clear()
            session.permanent = True # Para dili dali ma-expire ang login
            session["user_id"] = uid
            session["role"] = role
            session["name"] = name
            session["is_verified"] = 1
            
            # Sakto imong redirect map, pero i-match nato sa imong route names
            redirect_map = {
                "admin": "/admin", # or /admin_dashboard depende sa imong route
                "teacher": "/teacher_dashboard", 
                "student": "/student_dashboard"
            }
            return jsonify({"success":True, "redirect": redirect_map.get(role, "/")})
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":f"Verification error: {str(e)}"})
    finally:
        db.close()

@app.route("/api/resend-code", methods=["POST"])
def api_resend():
    data = request.json
    email = data.get("email","").strip().lower()
    vtype = data.get("type","login")
    db = get_db()
    
    try:
        # 1. Siguraduhon nga ang user nag-exist
        user = db.execute("SELECT id, is_verified FROM users WHERE email=?", (email,)).fetchone()
        if not user:
            return jsonify({"error": "Email not found."})
        
        # 2. Generate og bag-ong code
        code = generate_code()
        
        # 3. I-store ang code sa verification_codes table
        store_code(db, user["id"], email, code, vtype)
        
        # 4. I-set ang Email Content depende sa vtype
        if vtype == "login":
            title = "Login Verification Code"
            msg = "Use this code to complete your login. It expires in 10 minutes."
        elif vtype == "register":
            title = "Account Verification Code"
            msg = "Use this code to verify your new account."
        else: # forgot-password
            title = "Password Reset Code"
            msg = "Use this code to reset your password."
            
        # 5. Send the email
        sent = send_email(email, f"ExamSys {title}", email_template(title, code, msg))
        
        if sent:
            print(f"[DEV] Resent code for {email}: {code}")
            return jsonify({"success": True, "message": "A new code has been sent to your email."})
        else:
            # Maski dili mo-send, i-print gihapon nato sa logs para sa development
            print(f"[DEV-ERROR] Failed to send email to {email}. Code was: {code}")
            return jsonify({"error": "Failed to send email. Please check your connection."})

    except Exception as e:
        print(f"Resend Error: {str(e)}") # Importante ni para makita sa Render Logs
        return jsonify({"error": f"Error: {str(e)}"})
    finally:
        db.close()

@app.route("/api/forgot-password", methods=["POST"])
def api_forgot():
    data = request.json
    email = (data.get("email","")).strip().lower()
    db = get_db()
    try:
        user = db.execute("SELECT id FROM users WHERE email=? AND role!='admin'", (email,)).fetchone()
        if not user:
            return jsonify({"error":"Email not found."})
        code = generate_code()
        store_code(db, user["id"], email, code, "reset")
        send_email(email, "ExamSys Password Reset",
                   email_template("Password Reset Code", code, "Use this code to reset your password. It expires in 10 minutes."))
        print(f"[DEV] Password reset code for {email}: {code}")
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":f"Error: {str(e)}"})
    finally:
        db.close()

@app.route("/api/reset-password", methods=["POST"])
def api_reset():
    data = request.json
    email = (data.get("email","")).strip().lower()
    code = data.get("code","").strip()
    new_password = data.get("new_password","")
    if len(new_password) < 6:
        return jsonify({"error":"Password must be at least 6 characters."})
    db = get_db()
    try:
        rec = db.execute(
            "SELECT * FROM verification_codes WHERE email=? AND type='reset' ORDER BY id DESC LIMIT 1",
            (email,)).fetchone()
        if not rec:
            return jsonify({"error":"No reset code found."})
        if rec["attempts"] >= 5:
            return jsonify({"error":"Too many attempts."})
        db.execute("UPDATE verification_codes SET attempts=attempts+1 WHERE id=?", (rec["id"],))
        db.commit()
        if datetime.strptime(rec["expires_at"], "%Y-%m-%d %H:%M:%S") < datetime.now():
            return jsonify({"error":"Code has expired."})
        if rec["code"] != code:
            return jsonify({"error":"Invalid code."})
        hashed = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
        db.execute("UPDATE users SET password=? WHERE email=?", (hashed, email))
        db.execute("DELETE FROM verification_codes WHERE email=? AND type='reset'", (email,))
        db.commit()
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":f"Error: {str(e)}"})
    finally:
        db.close()

@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"success":True})


# ─────────────────────────────────────────────
#  SIDEBAR HELPER
# ─────────────────────────────────────────────
def sidebar(role, active="dashboard"):
    name = session.get("name","User")
    initial = name[0].upper() if name else "U"
    nav_items = {
        "admin": [
            ("dashboard","Dashboard","M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z","M9 22V12h6v10"),
            ("courses","Courses","M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253","",""),
            ("users","Users","M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2","M23 21v-2a4 4 0 00-3-3.87","M16 3.13a4 4 0 010 7.75","M9 7a4 4 0 100 8 4 4 0 000-8z"),
        ],
        "teacher": [
            ("dashboard","Dashboard","M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z","M9 22V12h6v10"),
            ("exams","My Exams","M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2","M9 12l2 2 4-4"),
            ("essays","Review Essays","M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z",""),
            ("results","Results","M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z",""),
        ],
        "student": [
            ("dashboard","Dashboard","M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z","M9 22V12h6v10"),
            ("exams","Available Exams","M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2",""),
            ("grades","My Grades","M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z",""),
        ]
    }
    items_html = ""
    role_label = {"admin":"Administrator","teacher":"Teacher","student":"Student"}.get(role, role)
    for item in nav_items.get(role, []):
        key, label = item[0], item[1]
        paths = "".join(f'<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="{p}"/>' for p in item[2:] if p)
        is_active = "active" if active == key else ""
        items_html += f"""
        <a href="/{role}/{key if key!='dashboard' else ''}" class="nav-item {is_active}">
          <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">{paths}</svg>
          <span>{label}</span>
        </a>"""
    return f"""
<button class="hamburger">☰</button>
<div class="layout">
  <aside class="sidebar">
    <div class="sidebar-logo">
      <div class="brand">
        <div class="brand-icon">E</div>
        <div><div class="brand-name">ExamSys</div><div class="brand-sub">Examination System</div></div>
      </div>
    </div>
    <nav class="sidebar-nav">
      <div class="nav-section">Menu</div>
      {items_html}
    </nav>
    <div class="sidebar-footer">
      <div class="user-pill">
        <div class="user-avatar">{initial}</div>
        <div class="user-info">
          <div class="name">{name}</div>
          <div class="role">{role_label}</div>
        </div>
      </div>
      <button class="logout-btn" onclick="logout()">Sign Out</button>
    </div>
  </aside>
  <main class="main">"""


# ─────────────────────────────────────────────
#  ADMIN ROUTES
# ─────────────────────────────────────────────
@app.route("/admin")
@app.route("/admin/")
@login_required
@role_required("admin")
def admin_dashboard():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) FROM users WHERE role!='admin'").fetchone()[0],
        "teachers": db.execute("SELECT COUNT(*) FROM users WHERE role='teacher'").fetchone()[0],
        "students": db.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0],
        "courses": db.execute("SELECT COUNT(*) FROM courses").fetchone()[0],
        "exams": db.execute("SELECT COUNT(*) FROM exams").fetchone()[0],
        "results": db.execute("SELECT COUNT(*) FROM results").fetchone()[0],
    }
    db.close()
    html = sidebar("admin","dashboard") + f"""
    <div class="topbar">
      <div><div class="page-title">Admin Dashboard</div><div class="page-sub">Welcome back, {session.get('name')}</div></div>
    </div>
    <div class="grid grid-3 mb-16" style="margin-bottom:24px">
      <div class="stat-card" style="animation-delay:.0s"><div class="stat-icon" style="background:#c0392b"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2M9 7a4 4 0 100 8 4 4 0 000-8z"/></svg></div><div><div class="stat-label">Total Users</div><div class="stat-value">{stats['users']}</div></div></div>
      <div class="stat-card" style="animation-delay:.1s"><div class="stat-icon" style="background:#2980b9"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/></svg></div><div><div class="stat-label">Courses</div><div class="stat-value">{stats['courses']}</div></div></div>
      <div class="stat-card" style="animation-delay:.2s"><div class="stat-icon" style="background:#27ae60"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/></svg></div><div><div class="stat-label">Total Exams</div><div class="stat-value">{stats['exams']}</div></div></div>
      <div class="stat-card" style="animation-delay:.3s"><div class="stat-icon" style="background:#8e44ad"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg></div><div><div class="stat-label">Teachers</div><div class="stat-value">{stats['teachers']}</div></div></div>
      <div class="stat-card" style="animation-delay:.4s"><div class="stat-icon" style="background:#f39c12"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197"/></svg></div><div><div class="stat-label">Students</div><div class="stat-value">{stats['students']}</div></div></div>
      <div class="stat-card" style="animation-delay:.5s"><div class="stat-icon" style="background:#16a085"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4M7.835 4.697a3.42 3.42 0 001.946-.806 3.42 3.42 0 014.438 0 3.42 3.42 0 001.946.806 3.42 3.42 0 013.138 3.138 3.42 3.42 0 00.806 1.946 3.42 3.42 0 010 4.438 3.42 3.42 0 00-.806 1.946 3.42 3.42 0 01-3.138 3.138 3.42 3.42 0 00-1.946.806 3.42 3.42 0 01-4.438 0 3.42 3.42 0 00-1.946-.806 3.42 3.42 0 01-3.138-3.138 3.42 3.42 0 00-.806-1.946 3.42 3.42 0 010-4.438 3.42 3.42 0 00.806-1.946 3.42 3.42 0 013.138-3.138z"/></svg></div><div><div class="stat-label">Submissions</div><div class="stat-value">{stats['results']}</div></div></div>
    </div>
    <div class="grid grid-2">
      <div class="card"><div class="card-header"><h3 class="card-title">Quick Actions</h3></div>
        <div style="display:flex;flex-direction:column;gap:10px">
          <a href="/admin/courses" class="btn btn-primary">Manage Courses</a>
          <a href="/admin/users" class="btn btn-secondary">Manage Users</a>
        </div>
      </div>
      <div class="card"><div class="card-header"><h3 class="card-title">System Info</h3></div>
        <table style="width:100%"><tr><td class="text-muted text-sm">Exams Completed</td><td class="font-bold">{stats['results']}</td></tr><tr><td class="text-muted text-sm">Active Courses</td><td class="font-bold">{stats['courses']}</td></tr></table>
      </div>
    </div>
  </main>
</div>"""
    return render(html, "Admin Dashboard")

@app.route("/admin/courses")
@login_required
@role_required("admin")
def admin_courses():
    db = get_db()
    courses = db.execute("SELECT * FROM courses ORDER BY id DESC").fetchall()
    db.close()
    rows = "".join(f"""<tr><td>{c['id']}</td><td>{c['course_name']}</td>
      <td><button class="btn btn-sm btn-warning" onclick="editCourse({c['id']},'{c['course_name']}')">Edit</button>
      <button class="btn btn-sm btn-danger" onclick="delCourse({c['id']})">Delete</button></td></tr>""" for c in courses)
    html = sidebar("admin","courses") + f"""
    <div class="topbar"><div><div class="page-title">Courses</div><div class="page-sub">Manage all courses</div></div>
      <button class="btn btn-primary" onclick="openModal('addCourse')">+ Add Course</button>
    </div>
    <div class="alert-zone"></div>
    <div class="card"><div class="table-wrap">
      <table><thead><tr><th>ID</th><th>Course Name</th><th>Actions</th></tr></thead>
      <tbody>{rows or '<tr><td colspan="3"><div class="empty-state"><div class="empty-icon">📚</div><p>No courses yet</p></div></td></tr>'}</tbody></table>
    </div></div>
    <!-- Add Modal -->
    <div class="modal-overlay" id="addCourse"><div class="modal">
      <div class="modal-header"><h3 class="modal-title">Add Course</h3><button class="modal-close" onclick="closeModal('addCourse')">×</button></div>
      <div class="form-group"><label class="form-label">Course Name</label><input id="courseName" class="form-input" placeholder="e.g. Mathematics 101"></div>
      <button class="btn btn-primary w-full" onclick="addCourse()">Add Course</button>
    </div></div>
    <!-- Edit Modal -->
    <div class="modal-overlay" id="editCourse"><div class="modal">
      <div class="modal-header"><h3 class="modal-title">Edit Course</h3><button class="modal-close" onclick="closeModal('editCourse')">×</button></div>
      <input type="hidden" id="editCourseId">
      <div class="form-group"><label class="form-label">Course Name</label><input id="editCourseName" class="form-input"></div>
      <button class="btn btn-primary w-full" onclick="saveCourse()">Save Changes</button>
    </div></div>
  </main></div>
<script>
function addCourse(){{
  const name=document.getElementById('courseName').value.trim();
  if(!name)return showAlert('Enter course name.');
  fetch('/api/admin/courses',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{name}})}})
  .then(r=>r.json()).then(d=>{{if(d.success)location.reload();else showAlert(d.error);}});
}}
function editCourse(id,name){{document.getElementById('editCourseId').value=id;document.getElementById('editCourseName').value=name;openModal('editCourse');}}
function saveCourse(){{
  const id=document.getElementById('editCourseId').value;
  const name=document.getElementById('editCourseName').value.trim();
  if(!name)return showAlert('Enter course name.');
  fetch('/api/admin/courses/'+id,{{method:'PUT',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{name}})}})
  .then(r=>r.json()).then(d=>{{if(d.success)location.reload();else showAlert(d.error);}});
}}
function delCourse(id){{
  if(!confirm('Delete this course?'))return;
  fetch('/api/admin/courses/'+id,{{method:'DELETE'}}).then(r=>r.json()).then(d=>{{if(d.success)location.reload();else showAlert(d.error);}});
}}
</script>"""
    return render(html, "Courses")

@app.route("/admin/users")
@login_required
@role_required("admin")
def admin_users():
    db = get_db()
    users = db.execute("SELECT * FROM users WHERE role!='admin' ORDER BY id DESC").fetchall()
    db.close()
    rows = "".join(f"""<tr><td>{u['id']}</td><td>{u['name']}</td><td>{u['email']}</td>
      <td><span class="badge badge-{'blue' if u['role']=='teacher' else 'green'}">{u['role']}</span></td>
      <td><select onchange="changeRole({u['id']},this.value)" class="form-input form-select" style="padding:4px 8px;font-size:12px;width:auto">
        <option {'selected' if u['role']=='student' else ''} value="student">Student</option>
        <option {'selected' if u['role']=='teacher' else ''} value="teacher">Teacher</option>
      </select></td>
      <td><button class="btn btn-sm btn-danger" onclick="delUser({u['id']})">Delete</button></td></tr>""" for u in users)
    html = sidebar("admin","users") + f"""
    <div class="topbar"><div><div class="page-title">Users</div><div class="page-sub">Manage all accounts</div></div></div>
    <div class="alert-zone"></div>
    <div class="card"><div class="table-wrap">
      <table><thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Role</th><th>Change Role</th><th>Actions</th></tr></thead>
      <tbody>{rows or '<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">👤</div><p>No users yet</p></div></td></tr>'}</tbody></table>
    </div></div>
  </main></div>
<script>
function changeRole(id,role){{
  fetch('/api/admin/users/'+id+'/role',{{method:'PUT',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{role}})}})
  .then(r=>r.json()).then(d=>{{if(d.success)showAlert('Role updated.','success');else showAlert(d.error);}});
}}
function delUser(id){{
  if(!confirm('Delete this user? This cannot be undone.'))return;
  fetch('/api/admin/users/'+id,{{method:'DELETE'}}).then(r=>r.json()).then(d=>{{if(d.success)location.reload();else showAlert(d.error);}});
}}
</script>"""
    return render(html, "Users")


# ─────────────────────────────────────────────
#  API - ADMIN
# ─────────────────────────────────────────────
@app.route("/api/admin/courses", methods=["POST"])
@login_required
@role_required("admin")
def api_add_course():
    name = (request.json.get("name","")).strip()
    if not name: return jsonify({"error":"Course name required."})
    db = get_db()
    try:
        db.execute("INSERT INTO courses (course_name) VALUES (?)", (name,))
        db.commit()
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":str(e)})
    finally:
        db.close()

@app.route("/api/admin/users/<int:uid>/role", methods=["PUT"])
@login_required
@role_required("admin")
def api_update_user_role(uid):
    data = request.json
    new_role = data.get("role")
    
    if new_role not in ["student", "teacher"]:
        return jsonify({"error": "Invalid role selection."})
        
    db = get_db()
    try:
        # Siguraduhon nga dili ma-usab ang role sa admin
        db.execute("UPDATE users SET role=? WHERE id=? AND role!='admin'", (new_role, uid))
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db.close()

@app.route("/api/admin/users/<int:uid>", methods=["DELETE"])
@login_required
@role_required("admin")
def api_del_user(uid):
    db = get_db()
    try:
        # 1. Kuhaa ang email sa user sa dili pa i-delete (para sa verification codes)
        user = db.execute("SELECT email FROM users WHERE id=? AND role!='admin'", (uid,)).fetchone()
        if not user:
            return jsonify({"error": "User not found or protected."})
            
        # 2. I-delete ang verification codes
        db.execute("DELETE FROM verification_codes WHERE email=?", (user['email'],))
        
        # 3. I-delete ang user
        db.execute("DELETE FROM users WHERE id=?", (uid,))
        
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)})
    finally:
        db.close()

@app.route("/api/admin/users/<int:uid>/role", methods=["PUT"])
@login_required
@role_required("admin")
def api_user_role(uid):
    role = request.json.get("role","")
    if role not in ["student","teacher"]:
        return jsonify({"error":"Invalid role."})
    db = get_db()
    try:
        db.execute("UPDATE users SET role=? WHERE id=? AND role!='admin'", (role,uid))
        db.commit()
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":str(e)})
    finally:
        db.close()


# ─────────────────────────────────────────────
#  TEACHER ROUTES
# ─────────────────────────────────────────────
@app.route("/teacher")
@app.route("/teacher/")
@login_required
@role_required("teacher")
def teacher_dashboard():
    db = get_db()
    tid = session["user_id"]
    stats = {
        "exams": db.execute("SELECT COUNT(*) FROM exams WHERE teacher_id=?", (tid,)).fetchone()[0],
        "students": db.execute("SELECT COUNT(DISTINCT student_id) FROM results r JOIN exams e ON r.exam_id=e.id WHERE e.teacher_id=?", (tid,)).fetchone()[0],
        "results": db.execute("SELECT COUNT(*) FROM results r JOIN exams e ON r.exam_id=e.id WHERE e.teacher_id=?", (tid,)).fetchone()[0],
        "essays": db.execute("""SELECT COUNT(*) FROM student_answers sa
            JOIN questions q ON sa.question_id=q.id
            JOIN exams e ON q.exam_id=e.id
            WHERE e.teacher_id=? AND q.type='essay' AND sa.answer IS NOT NULL AND sa.answer!=''
            AND NOT EXISTS(SELECT 1 FROM essay_reviews er WHERE er.answer_id=sa.id)""", (tid,)).fetchone()[0],
    }
    recent_exams = db.execute("""SELECT e.*,c.course_name,
        (SELECT COUNT(*) FROM results r WHERE r.exam_id=e.id) as submissions
        FROM exams e JOIN courses c ON e.course_id=c.id WHERE e.teacher_id=? ORDER BY e.id DESC LIMIT 5""", (tid,)).fetchall()
    db.close()
    exam_rows = "".join(f"""<tr><td>{e['title']}</td><td>{e['course_name']}</td><td>{e['timer_minutes']} min</td>
      <td>{e['submissions']}</td><td><a href="/teacher/exams/{e['id']}/results" class="btn btn-sm btn-secondary">View</a></td></tr>""" for e in recent_exams)
    html = sidebar("teacher","dashboard") + f"""
    <div class="topbar"><div><div class="page-title">Teacher Dashboard</div><div class="page-sub">Welcome, {session.get('name')}</div></div>
      <a href="/teacher/exams/create" class="btn btn-primary">+ Create Exam</a>
    </div>
    <div class="grid grid-4" style="margin-bottom:24px">
      <div class="stat-card"><div class="stat-icon" style="background:#c0392b"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2"/></svg></div><div><div class="stat-label">My Exams</div><div class="stat-value">{stats['exams']}</div></div></div>
      <div class="stat-card"><div class="stat-icon" style="background:#2980b9"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2M9 7a4 4 0 100 8 4 4 0 000-8z"/></svg></div><div><div class="stat-label">Students Tested</div><div class="stat-value">{stats['students']}</div></div></div>
      <div class="stat-card"><div class="stat-icon" style="background:#27ae60"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4"/></svg></div><div><div class="stat-label">Submissions</div><div class="stat-value">{stats['results']}</div></div></div>
      <div class="stat-card"><div class="stat-icon" style="background:#f39c12"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5"/></svg></div><div><div class="stat-label">Pending Essays</div><div class="stat-value">{stats['essays']}</div></div></div>
    </div>
    <div class="card">
      <div class="card-header"><h3 class="card-title">Recent Exams</h3><a href="/teacher/exams" class="btn btn-sm btn-secondary">View All</a></div>
      <div class="table-wrap">
        <table><thead><tr><th>Exam Title</th><th>Course</th><th>Duration</th><th>Submissions</th><th>Actions</th></tr></thead>
        <tbody>{exam_rows or '<tr><td colspan="5"><div class="empty-state"><div class="empty-icon">📝</div><p>No exams yet. <a href="/teacher/exams/create" style="color:var(--red)">Create your first exam</a></p></div></td></tr>'}</tbody></table>
      </div>
    </div>
  </main></div>"""
    return render(html, "Teacher Dashboard")

@app.route("/teacher/exams")
@login_required
@role_required("teacher")
def teacher_exams():
    db = get_db()
    exams = db.execute("""SELECT e.*,c.course_name,
        (SELECT COUNT(*) FROM results r WHERE r.exam_id=e.id) as submissions,
        (SELECT COUNT(*) FROM questions q WHERE q.exam_id=e.id) as q_count
        FROM exams e JOIN courses c ON e.course_id=c.id
        WHERE e.teacher_id=? ORDER BY e.id DESC""", (session["user_id"],)).fetchall()
    db.close()
    rows = "".join(f"""<tr><td>{e['title']}</td><td>{e['course_name']}</td><td>{e['q_count']} Qs</td>
      <td>{e['timer_minutes']} min</td><td>{e['submissions']}</td>
      <td>
        <a href="/teacher/exams/{e['id']}/edit" class="btn btn-sm btn-warning">Edit</a>
        <a href="/teacher/exams/{e['id']}/results" class="btn btn-sm btn-secondary">Results</a>
        <button class="btn btn-sm btn-danger" onclick="delExam({e['id']})">Delete</button>
      </td></tr>""" for e in exams)
    html = sidebar("teacher","exams") + f"""
    <div class="topbar"><div><div class="page-title">My Exams</div></div><a href="/teacher/exams/create" class="btn btn-primary">+ Create Exam</a></div>
    <div class="alert-zone"></div>
    <div class="card"><div class="table-wrap">
      <table><thead><tr><th>Title</th><th>Course</th><th>Questions</th><th>Duration</th><th>Submissions</th><th>Actions</th></tr></thead>
      <tbody>{rows or '<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">📝</div><p>No exams yet</p></div></td></tr>'}</tbody></table>
    </div></div>
  </main></div>
<script>
function delExam(id){{
  if(!confirm('Delete this exam and all its data?'))return;
  fetch('/api/teacher/exams/'+id,{{method:'DELETE'}}).then(r=>r.json()).then(d=>{{if(d.success)location.reload();else showAlert(d.error);}});
}}
</script>"""
    return render(html, "My Exams")

@app.route("/teacher/exams/create")
@login_required
@role_required("teacher")
def teacher_create_exam():
    db = get_db()
    courses = db.execute("SELECT * FROM courses ORDER BY course_name").fetchall()
    db.close()
    course_opts = "".join(f'<option value="{c["id"]}">{c["course_name"]}</option>' for c in courses)
    html = sidebar("teacher","exams") + f"""
    <div class="topbar"><div><div class="page-title">Create Exam</div><div class="page-sub">Add questions and configure the exam</div></div></div>
    <div class="alert-zone"></div>
    <div class="grid grid-2" style="align-items:start">
      <div class="card">
        <h3 class="card-title" style="margin-bottom:20px">Exam Settings</h3>
        <div class="form-group"><label class="form-label">Exam Title</label><input id="examTitle" class="form-input" placeholder="e.g. Midterm Examination"></div>
        <div class="form-group"><label class="form-label">Course</label><select id="examCourse" class="form-input form-select">{course_opts}</select></div>
        <div class="form-group"><label class="form-label">Time Limit (minutes)</label><input id="examTimer" type="number" class="form-input" value="60" min="5"></div>
        <div class="form-group"><label class="form-label">Passing Score (%)</label><input id="examPass" type="number" class="form-input" value="60" min="0" max="100"></div>
      </div>
      <div class="card">
        <div class="flex justify-between items-center mb-16">
          <h3 class="card-title">Questions</h3>
          <button class="btn btn-primary btn-sm" onclick="addQuestion()">+ Add Question</button>
        </div>
        <div id="questions-list"></div>
        <div class="text-center text-muted text-sm" id="no-q-msg">No questions added yet.</div>
      </div>
    </div>
    <div style="margin-top:20px;text-align:right">
      <button class="btn btn-primary" onclick="saveExam()">Save Exam</button>
    </div>
  </main></div>
<script>
let questions=[];
function addQuestion(){{
  const idx=questions.length;
  questions.push({{type:'mcq',text:'',choices:['','','',''],correct:'A',points:1}});
  renderQuestions();
}}
function removeQ(i){{questions.splice(i,1);renderQuestions();}}
function renderQuestions(){{
  const list=document.getElementById('questions-list');
  const noMsg=document.getElementById('no-q-msg');
  noMsg.style.display=questions.length?'none':'block';
  list.innerHTML=questions.map((q,i)=>{{
    let choicesHtml='';
    if(q.type==='mcq'){{
      const letters='ABCDEFGH';
      choicesHtml=`<div style="margin-top:12px">
        <label class="form-label">Choices</label>
        ${{[0,1,2,3].map(ci=>`<div style="display:flex;gap:8px;margin-bottom:6px">
          <span style="width:24px;padding-top:10px;font-weight:700;color:var(--red)">${{letters[ci]}}</span>
          <input class="form-input flex-1" placeholder="Choice ${{letters[ci]}}" value="${{q.choices[ci]||''}}" onchange="questions[${{i}}].choices[${{ci}}]=this.value">
        </div>`).join('')}}
        <div class="form-group"><label class="form-label">Correct Answer</label>
        <select class="form-input form-select" onchange="questions[${{i}}].correct=this.value">
          ${{['A','B','C','D'].map(l=>`<option ${{q.correct===l?'selected':''}} value="${{l}}">${{l}}</option>`).join('')}}
        </select></div>
      </div>`;
    }}else if(q.type==='tf'){{
      choicesHtml=`<div class="form-group mt-8"><label class="form-label">Correct Answer</label>
        <select class="form-input form-select" onchange="questions[${{i}}].correct=this.value">
          <option ${{q.correct==='True'?'selected':''}} value="True">True</option>
          <option ${{q.correct==='False'?'selected':''}} value="False">False</option>
        </select></div>`;
    }}else if(q.type==='identification'){{
      choicesHtml=`<div class="form-group mt-8"><label class="form-label">Correct Answer</label>
        <input class="form-input" placeholder="Expected answer" value="${{q.correct||''}}" onchange="questions[${{i}}].correct=this.value"></div>`;
    }}
    return `<div class="question-card" style="margin-bottom:12px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
        <span style="font-weight:700;font-size:13px;color:var(--red)">Q${{i+1}}</span>
        <button class="btn btn-sm btn-danger" onclick="removeQ(${{i}})">Remove</button>
      </div>
      <div class="form-group"><label class="form-label">Question Type</label>
        <select class="form-input form-select" onchange="questions[${{i}}].type=this.value;renderQuestions()">
          <option ${{q.type==='mcq'?'selected':''}} value="mcq">Multiple Choice (A-D)</option>
          <option ${{q.type==='tf'?'selected':''}} value="tf">True / False</option>
          <option ${{q.type==='essay'?'selected':''}} value="essay">Essay</option>
          <option ${{q.type==='identification'?'selected':''}} value="identification">Identification</option>
        </select>
      </div>
      <div class="form-group"><label class="form-label">Question</label>
        <textarea class="form-input" rows="2" onchange="questions[${{i}}].text=this.value">${{q.text}}</textarea>
      </div>
      <div class="form-group"><label class="form-label">Points</label>
        <input type="number" class="form-input" value="${{q.points}}" min="0.5" step="0.5" onchange="questions[${{i}}].points=parseFloat(this.value)" style="max-width:100px">
      </div>
      ${{choicesHtml}}
    </div>`;
  }}).join('');
}}
function saveExam(){{
  const title=document.getElementById('examTitle').value.trim();
  const course_id=document.getElementById('examCourse').value;
  const timer=parseInt(document.getElementById('examTimer').value);
  const passing=parseFloat(document.getElementById('examPass').value);
  if(!title)return showAlert('Enter exam title.');
  if(!questions.length)return showAlert('Add at least one question.');
  for(let i=0;i<questions.length;i++){{
    if(!questions[i].text.trim())return showAlert(`Question ${{i+1}} text is empty.`);
    if(questions[i].type==='mcq'){{
      if(questions[i].choices.some(c=>!c.trim()))return showAlert(`Fill all choices for Q${{i+1}}.`);
    }}
  }}
  fetch('/api/teacher/exams',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{title,course_id,timer_minutes:timer,passing_score:passing,questions}})}})
  .then(r=>r.json()).then(d=>{{
    if(d.success){{showAlert('Exam created successfully!','success');setTimeout(()=>location.href='/teacher/exams',1500);}}
    else showAlert(d.error||'Failed to save exam.');
  }});
}}
renderQuestions();
</script>"""
    return render(html, "Create Exam")

@app.route("/teacher/exams/<int:eid>/results")
@login_required
@role_required("teacher")
def teacher_exam_results(eid):
    db = get_db()
    exam = db.execute("SELECT e.*,c.course_name FROM exams e JOIN courses c ON e.course_id=c.id WHERE e.id=? AND e.teacher_id=?",
                      (eid, session["user_id"])).fetchone()
    if not exam:
        db.close()
        return "Exam not found", 404
    results = db.execute("""SELECT r.*,u.name,u.email FROM results r
        JOIN users u ON r.student_id=u.id WHERE r.exam_id=? ORDER BY r.percentage DESC""", (eid,)).fetchall()
    db.close()
    rows = "".join(f"""<tr><td>{r['name']}</td><td>{r['email']}</td>
      <td>{r['score']:.1f}</td><td>{r['percentage']:.1f}%</td>
      <td><span class="badge badge-{'green' if r['percentage']>=exam['passing_score'] else 'red'}">
        {'Pass' if r['percentage']>=exam['passing_score'] else 'Fail'}</span></td>
      <td>{r['submitted_at'][:16]}</td></tr>""" for r in results)
    html = sidebar("teacher","exams") + f"""
    <div class="topbar">
      <div><div class="page-title">{exam['title']}</div><div class="page-sub">{exam['course_name']} · {exam['timer_minutes']} min · Passing: {exam['passing_score']}%</div></div>
      <div style="display:flex;gap:10px">
        <button class="btn btn-secondary" onclick="exportPDF()">Export PDF</button>
        <button class="btn btn-success" onclick="exportExcel()">Export Excel</button>
      </div>
    </div>
    <div class="card"><div class="table-wrap">
      <table><thead><tr><th>Student</th><th>Email</th><th>Score</th><th>Percentage</th><th>Status</th><th>Submitted</th></tr></thead>
      <tbody>{rows or '<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">📊</div><p>No submissions yet</p></div></td></tr>'}</tbody></table>
    </div></div>
  </main></div>
<script>
function exportPDF(){{window.open('/api/teacher/exams/{eid}/export/pdf','_blank');}}
function exportExcel(){{window.open('/api/teacher/exams/{eid}/export/excel','_blank');}}
</script>"""
    return render(html, "Exam Results")

@app.route("/teacher/essays")
@login_required
@role_required("teacher")
def teacher_essays():
    db = get_db()
    essays = db.execute("""SELECT sa.id as answer_id, sa.answer, u.name as student_name,
        q.question_text, q.points as max_points, e.title as exam_title,
        er.points_given, er.feedback
        FROM student_answers sa
        JOIN questions q ON sa.question_id=q.id
        JOIN exams e ON q.exam_id=e.id
        JOIN users u ON sa.student_id=u.id
        LEFT JOIN essay_reviews er ON er.answer_id=sa.id
        WHERE e.teacher_id=? AND q.type='essay'
        ORDER BY sa.id DESC""", (session["user_id"],)).fetchall()
    db.close()
    cards = "".join(f"""<div class="card" style="margin-bottom:16px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px">
        <div><div class="font-bold">{e['student_name']}</div><div class="text-sm text-muted">{e['exam_title']}</div></div>
        <span class="badge {'badge-green' if e['points_given'] is not None else 'badge-orange'}">{'Reviewed' if e['points_given'] is not None else 'Pending'}</span>
      </div>
      <p class="text-sm font-bold" style="margin-bottom:6px">Q: {e['question_text']}</p>
      <p class="text-sm text-muted" style="margin-bottom:12px;white-space:pre-wrap">{e['answer'] or '(No answer)'}</p>
      <div style="display:flex;gap:12px;align-items:center">
        <input type="number" id="pts_{e['answer_id']}" class="form-input" placeholder="Points" value="{e['points_given'] or ''}" max="{e['max_points']}" style="max-width:100px">
        <input type="text" id="fb_{e['answer_id']}" class="form-input flex-1" placeholder="Feedback (optional)" value="{e['feedback'] or ''}">
        <button class="btn btn-primary btn-sm" onclick="saveReview({e['answer_id']})">Save</button>
      </div>
      <p class="text-sm text-muted mt-8">Max points: {e['max_points']}</p>
    </div>""" for e in essays)
    html = sidebar("teacher","essays") + f"""
    <div class="topbar"><div><div class="page-title">Essay Reviews</div><div class="page-sub">Review and grade student essay answers</div></div></div>
    <div class="alert-zone"></div>
    {cards or '<div class="empty-state"><div class="empty-icon">✏️</div><p>No essay answers to review</p></div>'}
  </main></div>
<script>
function saveReview(id){{
  const pts=parseFloat(document.getElementById('pts_'+id).value);
  const fb=document.getElementById('fb_'+id).value;
  if(isNaN(pts))return showAlert('Enter valid points.');
  fetch('/api/teacher/essays/'+id,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{points:pts,feedback:fb}})}})
  .then(r=>r.json()).then(d=>{{if(d.success)showAlert('Review saved!','success');else showAlert(d.error);}});
}}
</script>"""
    return render(html, "Essays")

@app.route("/teacher/results")
@login_required
@role_required("teacher")
def teacher_results():
    db = get_db()
    exams = db.execute("SELECT e.*,c.course_name FROM exams e JOIN courses c ON e.course_id=c.id WHERE e.teacher_id=? ORDER BY e.id DESC",
                       (session["user_id"],)).fetchall()
    db.close()
    links = "".join(f'<a href="/teacher/exams/{e["id"]}/results" class="btn btn-secondary" style="margin-bottom:8px">{e["title"]} ({e["course_name"]})</a><br>' for e in exams)
    html = sidebar("teacher","results") + f"""
    <div class="topbar"><div><div class="page-title">Exam Results</div></div></div>
    <div class="card">
      <h3 class="card-title" style="margin-bottom:20px">Select an Exam</h3>
      {links or '<div class="empty-state"><div class="empty-icon">📊</div><p>No exams created yet</p></div>'}
    </div>
  </main></div>"""
    return render(html, "Results")


# ─────────────────────────────────────────────
#  API - TEACHER
# ─────────────────────────────────────────────
@app.route("/api/teacher/exams", methods=["POST"])
@login_required
@role_required("teacher")
def api_create_exam():
    data = request.json
    title = (data.get("title","")).strip()
    course_id = data.get("course_id")
    timer = data.get("timer_minutes", 60)
    passing = data.get("passing_score", 60)
    questions = data.get("questions", [])
    if not title: return jsonify({"error":"Title required."})
    if not questions: return jsonify({"error":"At least one question required."})
    db = get_db()
    try:
        cur = db.execute("INSERT INTO exams (course_id,teacher_id,title,timer_minutes,passing_score) VALUES (?,?,?,?,?)",
                         (course_id, session["user_id"], title, timer, passing))
        eid = cur.lastrowid
        for q in questions:
            choices_json = json.dumps(q.get("choices",[])) if q.get("type") == "mcq" else None
            db.execute("INSERT INTO questions (exam_id,question_text,type,choices,correct_answer,points) VALUES (?,?,?,?,?,?)",
                       (eid, q["text"], q["type"], choices_json, q.get("correct",""), q.get("points",1)))
        db.commit()
        return jsonify({"success":True, "exam_id":eid})
    except Exception as e:
        return jsonify({"error":str(e)})
    finally:
        db.close()

@app.route("/api/teacher/exams/<int:eid>", methods=["DELETE"])
@login_required
@role_required("teacher")
def api_del_exam(eid):
    db = get_db()
    try:
        exam = db.execute("SELECT id FROM exams WHERE id=? AND teacher_id=?", (eid, session["user_id"])).fetchone()
        if not exam: return jsonify({"error":"Exam not found."})
        db.execute("DELETE FROM student_answers WHERE exam_id=?", (eid,))
        db.execute("DELETE FROM results WHERE exam_id=?", (eid,))
        db.execute("DELETE FROM questions WHERE exam_id=?", (eid,))
        db.execute("DELETE FROM exams WHERE id=?", (eid,))
        db.commit()
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":str(e)})
    finally:
        db.close()

@app.route("/api/teacher/essays/<int:aid>", methods=["POST"])
@login_required
@role_required("teacher")
def api_review_essay(aid):
    data = request.json
    points = data.get("points", 0)
    feedback = data.get("feedback","")
    db = get_db()
    try:
        existing = db.execute("SELECT id FROM essay_reviews WHERE answer_id=?", (aid,)).fetchone()
        if existing:
            db.execute("UPDATE essay_reviews SET points_given=?,feedback=?,teacher_id=?,reviewed_at=CURRENT_TIMESTAMP WHERE answer_id=?",
                       (points, feedback, session["user_id"], aid))
        else:
            db.execute("INSERT INTO essay_reviews (answer_id,teacher_id,points_given,feedback) VALUES (?,?,?,?)",
                       (aid, session["user_id"], points, feedback))
        db.execute("UPDATE student_answers SET is_correct=? WHERE id=?", (1 if points > 0 else 0, aid))
        db.commit()
        return jsonify({"success":True})
    except Exception as e:
        return jsonify({"error":str(e)})
    finally:
        db.close()

@app.route("/api/teacher/exams/<int:eid>/export/pdf")
@login_required
@role_required("teacher")
def export_pdf(eid):
    db = get_db()
    exam = db.execute("SELECT e.*,c.course_name FROM exams e JOIN courses c ON e.course_id=c.id WHERE e.id=? AND e.teacher_id=?",
                      (eid, session["user_id"])).fetchone()
    if not exam:
        db.close()
        return "Not found", 404
    results = db.execute("""SELECT r.*,u.name,u.email FROM results r
        JOIN users u ON r.student_id=u.id WHERE r.exam_id=? ORDER BY r.percentage DESC""", (eid,)).fetchall()
    db.close()
    rows = "".join(f"<tr><td>{r['name']}</td><td>{r['email']}</td><td>{r['score']:.1f}</td><td>{r['percentage']:.1f}%</td><td>{'Pass' if r['percentage']>=exam['passing_score'] else 'Fail'}</td></tr>" for r in results)
    html = f"""<html><head><style>body{{font-family:Arial,sans-serif;padding:40px}}h1{{color:#c0392b}}table{{width:100%;border-collapse:collapse}}th,td{{border:1px solid #ddd;padding:8px;text-align:left}}th{{background:#c0392b;color:#fff}}</style></head>
<body><h1>{exam['title']}</h1><p>Course: {exam['course_name']} | Passing Score: {exam['passing_score']}%</p>
<h2>Results</h2><table><thead><tr><th>Name</th><th>Email</th><th>Score</th><th>Percentage</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table>
<p style="margin-top:20px;color:#888;font-size:12px">Generated by ExamSys · {datetime.now().strftime('%Y-%m-%d %H:%M')}</p></body></html>"""
    resp = make_response(html)
    resp.headers["Content-Type"] = "text/html"
    resp.headers["Content-Disposition"] = f'attachment; filename="results_{eid}.html"'
    return resp

@app.route("/api/teacher/exams/<int:eid>/export/excel")
@login_required
@role_required("teacher")
def export_excel(eid):
    db = get_db()
    exam = db.execute("SELECT * FROM exams WHERE id=? AND teacher_id=?", (eid, session["user_id"])).fetchone()
    if not exam:
        db.close()
        return "Not found", 404
    results = db.execute("""SELECT r.*,u.name,u.email FROM results r
        JOIN users u ON r.student_id=u.id WHERE r.exam_id=? ORDER BY r.percentage DESC""", (eid,)).fetchall()
    db.close()
    lines = ["Name,Email,Score,Percentage,Status,Submitted"]
    for r in results:
        status = "Pass" if r["percentage"] >= exam["passing_score"] else "Fail"
        lines.append(f'"{r["name"]}","{r["email"]}",{r["score"]:.1f},{r["percentage"]:.1f},{status},{r["submitted_at"][:16]}')
    csv_data = "\n".join(lines)
    resp = make_response(csv_data)
    resp.headers["Content-Type"] = "text/csv"
    resp.headers["Content-Disposition"] = f'attachment; filename="results_{eid}.csv"'
    return resp


# ─────────────────────────────────────────────
#  STUDENT ROUTES
# ─────────────────────────────────────────────
@app.route("/student")
@app.route("/student/")
@login_required
@role_required("student")
def student_dashboard():
    db = get_db()
    sid = session["user_id"]
    taken_ids = [r["exam_id"] for r in db.execute("SELECT exam_id FROM results WHERE student_id=?", (sid,)).fetchall()]
    available = db.execute("""SELECT e.*,c.course_name FROM exams e JOIN courses c ON e.course_id=c.id
        WHERE e.id NOT IN ({}) AND e.is_active=1 ORDER BY e.id DESC""".format(
        ",".join(str(i) for i in taken_ids) if taken_ids else "0")).fetchall()
    grades = db.execute("""SELECT r.*,e.title,e.passing_score,c.course_name FROM results r
        JOIN exams e ON r.exam_id=e.id JOIN courses c ON e.course_id=c.id
        WHERE r.student_id=? ORDER BY r.id DESC""", (sid,)).fetchall()
    db.close()
    avail_cards = "".join(f"""<div class="card" style="margin-bottom:12px">
      <div class="flex justify-between items-center">
        <div><div class="font-bold">{e['title']}</div><div class="text-sm text-muted">{e['course_name']} · {e['timer_minutes']} min</div></div>
        <a href="/student/exam/{e['id']}" class="btn btn-primary btn-sm">Take Exam</a>
      </div></div>""" for e in available)
    grade_rows = "".join(f"""<tr><td>{g['title']}</td><td>{g['course_name']}</td>
      <td>{g['score']:.1f}</td><td>{g['percentage']:.1f}%</td>
      <td><span class="badge {'badge-green' if g['percentage']>=g['passing_score'] else 'badge-red'}">
        {'Pass' if g['percentage']>=g['passing_score'] else 'Fail'}</span></td></tr>""" for g in grades)
    html = sidebar("student","dashboard") + f"""
    <div class="topbar"><div><div class="page-title">My Dashboard</div><div class="page-sub">Welcome, {session.get('name')}</div></div></div>
    <div class="grid grid-2">
      <div>
        <h3 style="margin-bottom:12px;font-family:'Syne',sans-serif">Available Exams ({len(available)})</h3>
        {avail_cards or '<div class="card"><div class="empty-state"><div class="empty-icon">🎉</div><p>No new exams available</p></div></div>'}
      </div>
      <div class="card">
        <h3 class="card-title" style="margin-bottom:16px">Grade History</h3>
        <div class="table-wrap">
          <table><thead><tr><th>Exam</th><th>Course</th><th>Score</th><th>%</th><th>Status</th></tr></thead>
          <tbody>{grade_rows or '<tr><td colspan="5"><div class="empty-state"><div class="empty-icon">📊</div><p>No grades yet</p></div></td></tr>'}</tbody></table>
        </div>
      </div>
    </div>
  </main></div>"""
    return render(html, "Dashboard")

@app.route("/student/exams")
@login_required
@role_required("student")
def student_exams():
    return redirect(url_for("student_dashboard"))

@app.route("/student/grades")
@login_required
@role_required("student")
def student_grades():
    db = get_db()
    grades = db.execute("""SELECT r.*,e.title,e.passing_score,c.course_name FROM results r
        JOIN exams e ON r.exam_id=e.id JOIN courses c ON e.course_id=c.id
        WHERE r.student_id=? ORDER BY r.id DESC""", (session["user_id"],)).fetchall()
    db.close()
    avg = sum(g["percentage"] for g in grades) / len(grades) if grades else 0
    rows = "".join(f"""<tr><td>{g['title']}</td><td>{g['course_name']}</td>
      <td>{g['score']:.1f}</td><td>{g['percentage']:.1f}%</td>
      <td><span class="badge {'badge-green' if g['percentage']>=g['passing_score'] else 'badge-red'}">
        {'Pass' if g['percentage']>=g['passing_score'] else 'Fail'}</span></td>
      <td>{g['submitted_at'][:16]}</td></tr>""" for g in grades)
    html = sidebar("student","grades") + f"""
    <div class="topbar"><div><div class="page-title">My Grades</div><div class="page-sub">Overall Average: {avg:.1f}%</div></div></div>
    <div class="card"><div class="table-wrap">
      <table><thead><tr><th>Exam</th><th>Course</th><th>Score</th><th>Percentage</th><th>Status</th><th>Date</th></tr></thead>
      <tbody>{rows or '<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">📊</div><p>No grades yet</p></div></td></tr>'}</tbody></table>
    </div></div>
  </main></div>"""
    return render(html, "My Grades")

@app.route("/student/exam/<int:eid>")
@login_required
@role_required("student")
def student_take_exam(eid):
    db = get_db()
    sid = session["user_id"]
    # Check if already taken
    already = db.execute("SELECT id FROM results WHERE student_id=? AND exam_id=?", (sid, eid)).fetchone()
    if already:
        db.close()
        return render(sidebar("student","exams") + """
        <div class="card text-center" style="margin:40px auto;max-width:400px">
          <div class="empty-icon" style="font-size:64px">🔒</div>
          <h2 style="margin:16px 0 8px">Already Submitted</h2>
          <p class="text-muted">You have already taken this exam. Only one attempt is allowed.</p>
          <a href="/student" class="btn btn-primary" style="margin-top:20px">Back to Dashboard</a>
        </div>
        </main></div>""", "Exam")
    exam = db.execute("SELECT * FROM exams WHERE id=? AND is_active=1", (eid,)).fetchone()
    if not exam:
        db.close()
        return "Exam not found", 404
    questions = db.execute("SELECT * FROM questions WHERE exam_id=?", (eid,)).fetchall()
    # Randomize order
    import random as rnd
    q_list = [dict(q) for q in questions]
    rnd.shuffle(q_list)
    db.close()
    q_json = json.dumps(q_list)
    html = sidebar("student","exams") + f"""
    <div class="topbar"><div><div class="page-title">{exam['title']}</div><div class="page-sub">{exam['timer_minutes']} minutes · {len(q_list)} questions</div></div>
      <div class="timer-display" id="timerDisplay">--:--</div>
    </div>
    <div class="grid grid-2" style="align-items:start">
      <div id="question-area"></div>
      <div>
        <div class="card" style="margin-bottom:16px">
          <h4 style="margin-bottom:12px;font-family:'Syne',sans-serif">Question Navigator</h4>
          <div class="q-nav" id="q-nav"></div>
          <div class="progress mt-8"><div class="progress-bar" id="q-progress" style="width:0%"></div></div>
          <p class="text-sm text-muted mt-8"><span id="answered-count">0</span>/{len(q_list)} answered</p>
        </div>
        <button class="btn btn-primary w-full" onclick="submitExam()" style="margin-bottom:10px">Submit Exam</button>
        <p class="text-sm text-muted text-center">You cannot retake this exam after submission</p>
      </div>
    </div>
  </main></div>
<script>
const EXAM_ID={eid}, TIMER_MINS={exam['timer_minutes']};
const QUESTIONS={q_json};
let answers={{}}, currentQ=0;
let timerEnd=Date.now()+TIMER_MINS*60*1000;

function renderQuestion(){{
  const q=QUESTIONS[currentQ];
  const letters='ABCDEFGH';
  let body='';
  if(q.type==='mcq'){{
    const choices=JSON.parse(q.choices||'[]');
    body=choices.map((c,i)=>`
      <div class="choice-item ${{answers[q.id]===letters[i]?'selected':''}}" onclick="selectAnswer('${{q.id}}','${{letters[i]}}')">
        <div class="choice-letter">${{letters[i]}}</div>
        <div>${{c}}</div>
      </div>`).join('');
  }}else if(q.type==='tf'){{
    body=['True','False'].map(v=>`
      <div class="choice-item ${{answers[q.id]===v?'selected':''}}" onclick="selectAnswer('${{q.id}}','${{v}}')">
        <div class="choice-letter">${{v[0]}}</div><div>${{v}}</div>
      </div>`).join('');
  }}else if(q.type==='essay'){{
    body=`<textarea class="form-input" rows="6" placeholder="Write your answer here..." onchange="answers[q.id]=this.value">${{answers[q.id]||''}}</textarea>`;
  }}else if(q.type==='identification'){{
    body=`<input class="form-input" placeholder="Your answer" value="${{answers[q.id]||''}}" oninput="answers[q.id]=this.value" style="font-size:16px">`;
  }}
  document.getElementById('question-area').innerHTML=`
    <div class="question-card">
      <div class="question-num">Question ${{currentQ+1}} of ${{QUESTIONS.length}} · ${{q.type.toUpperCase()}} · ${{q.points}} pt(s)</div>
      <div class="question-text">${{q.question_text}}</div>
      ${{body}}
      <div style="display:flex;justify-content:space-between;margin-top:20px">
        ${{currentQ>0?'<button class="btn btn-secondary" onclick="goQ(currentQ-1)">← Previous</button>':'<span></span>'}}
        ${{currentQ<QUESTIONS.length-1?'<button class="btn btn-primary" onclick="goQ(currentQ+1)">Next →</button>':'<button class="btn btn-success" onclick="submitExam()">Submit Exam</button>'}}
      </div>
    </div>`;
  renderNav();
}}
function selectAnswer(qid,val){{
  answers[qid]=val; renderQuestion();
}}
function goQ(i){{currentQ=i;renderQuestion();}}
function renderNav(){{
  const nav=document.getElementById('q-nav');
  nav.innerHTML=QUESTIONS.map((q,i)=>`<div class="q-dot ${{i===currentQ?'current':''}} ${{answers[q.id]!==undefined?'answered':''}}" onclick="goQ(${{i}})">${{i+1}}</div>`).join('');
  const answered=Object.keys(answers).length;
  document.getElementById('answered-count').textContent=answered;
  document.getElementById('q-progress').style.width=(answered/QUESTIONS.length*100)+'%';
}}
function updateTimer(){{
  const left=Math.max(0,timerEnd-Date.now());
  const m=Math.floor(left/60000),s=Math.floor((left%60000)/1000);
  const disp=document.getElementById('timerDisplay');
  disp.textContent=String(m).padStart(2,'0')+':'+String(s).padStart(2,'0');
  if(left<300000)disp.classList.add('warning');
  if(left<60000&&left%10000<1000)alert('⚠️ Time is almost up!');
  if(left===0)submitExam();
}}
function submitExam(){{
  if(!confirm('Submit exam now? You cannot change answers after submission.'))return;
  fetch('/api/student/submit',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{exam_id:EXAM_ID,answers}})}})
  .then(r=>r.json()).then(d=>{{
    if(d.success){{
      alert(`Exam submitted!\\nScore: ${{d.score}} / ${{d.total}}\\nPercentage: ${{d.percentage.toFixed(1)}}%\\nStatus: ${{d.passed?'PASSED ✅':'FAILED ❌'}}`);
      location.href='/student';
    }}else alert('Error: '+(d.error||'Submission failed'));
  }});
}}
renderQuestion();
setInterval(updateTimer,1000);
updateTimer();
</script>"""
    return render(html, "Take Exam")


# ─────────────────────────────────────────────
#  API - STUDENT
# ─────────────────────────────────────────────
@app.route("/api/student/submit", methods=["POST"])
@login_required
@role_required("student")
def api_submit_exam():
    data = request.json
    exam_id = data.get("exam_id")
    answers = data.get("answers", {})
    sid = session["user_id"]
    db = get_db()
    try:
        # Check duplicate
        if db.execute("SELECT id FROM results WHERE student_id=? AND exam_id=?", (sid, exam_id)).fetchone():
            return jsonify({"error":"You have already submitted this exam."})
        exam = db.execute("SELECT * FROM exams WHERE id=?", (exam_id,)).fetchone()
        if not exam:
            return jsonify({"error":"Exam not found."})
        questions = db.execute("SELECT * FROM questions WHERE exam_id=?", (exam_id,)).fetchall()
        score = 0
        total_points = sum(q["points"] for q in questions)
        for q in questions:
            qid = str(q["id"])
            ans = answers.get(qid, "")
            is_correct = 0
            if q["type"] in ["mcq","tf","identification"]:
                correct = (q["correct_answer"] or "").strip().lower()
                given = (ans or "").strip().lower()
                if correct == given:
                    score += q["points"]
                    is_correct = 1
            # Essay stored as-is (manual grading)
            db.execute("INSERT INTO student_answers (student_id,exam_id,question_id,answer,is_correct) VALUES (?,?,?,?,?)",
                       (sid, exam_id, q["id"], ans, is_correct))
        pct = (score / total_points * 100) if total_points > 0 else 0
        db.execute("INSERT INTO results (student_id,exam_id,score,percentage) VALUES (?,?,?,?)",
                   (sid, exam_id, score, pct))
        db.commit()
        return jsonify({"success":True, "score":score, "total":total_points,
                        "percentage":pct, "passed":pct>=exam["passing_score"]})
    except Exception as e:
        return jsonify({"error":str(e)})
    finally:
        db.close()


# ─────────────────────────────────────────────
#  SHORTCUTS
# ─────────────────────────────────────────────
@app.route("/admin/courses")
def admin_courses_redir():
    return redirect(url_for("admin_courses"))

# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    print("\n" + "="*55)
    print("  ExamSys · Online Examination System")
    print("="*55)
    print("  URL:   http://localhost:5000")
    print("  Admin: admin@admin.com / admin123")
    print("="*55)
    print("  NOTE: Check console for email verification")
    print("        codes if SMTP is not configured.")
    print("="*55 + "\n")
    app.run(debug=True, port=5000)
