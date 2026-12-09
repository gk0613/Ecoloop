"""EcoLoop — campus resource sharing platform."""
from flask import Flask, request, jsonify, session, render_template, g
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
import sqlite3, os, re

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("ECOLOOP_DATA_DIR", BASE_DIR))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE = Path(os.environ.get("DATABASE_PATH", DATA_DIR / "database.db"))
app = Flask(__name__, template_folder=str(BASE_DIR / "templates"), static_folder=str(BASE_DIR / "static"))
app.config.update(
    SECRET_KEY=os.environ.get("ECOLOOP_SECRET_KEY", "local-only-change-this-secret-before-deploying"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

CATEGORIES = ["Books", "Electronics", "Stationery", "Lab Equipment", "Furniture", "Sports", "Other"]
CONDITIONS = ["New", "Like New", "Good", "Fair"]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(str(DATABASE), timeout=20)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 20000")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(str(DATABASE))
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
      email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, college TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS listings (
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      title TEXT NOT NULL, description TEXT, category TEXT NOT NULL,
      condition TEXT NOT NULL, status TEXT DEFAULT 'available',
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS exchanges (
      id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER NOT NULL,
      requester_id INTEGER NOT NULL, owner_id INTEGER NOT NULL,
      status TEXT DEFAULT 'pending', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(listing_id) REFERENCES listings(id),
      FOREIGN KEY(requester_id) REFERENCES users(id),
      FOREIGN KEY(owner_id) REFERENCES users(id)
    );
    CREATE INDEX IF NOT EXISTS idx_listings_status ON listings(status);
    CREATE INDEX IF NOT EXISTS idx_listings_user ON listings(user_id);
    CREATE INDEX IF NOT EXISTS idx_exchanges_owner ON exchanges(owner_id, status);
    CREATE INDEX IF NOT EXISTS idx_exchanges_requester ON exchanges(requester_id, status);
    """)
    # Serialize additive migrations when multiple production workers start together.
    db.execute("BEGIN IMMEDIATE")
    # Safe, additive migration for profiles created by earlier EcoLoop versions.
    cols = {r[1] for r in db.execute("PRAGMA table_info(users)")}
    if "bio" not in cols: db.execute("ALTER TABLE users ADD COLUMN bio TEXT NOT NULL DEFAULT ''")
    if "updated_at" not in cols: db.execute("ALTER TABLE users ADD COLUMN updated_at TIMESTAMP")
    db.commit(); db.close()


def fail(message, code=400):
    return jsonify({"error": message}), code


def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return fail("Please log in to continue.", 401)
        return fn(*args, **kwargs)
    return wrapped


def current_user_row():
    return get_db().execute("SELECT id,name,email,college,bio FROM users WHERE id=?", (session["user_id"],)).fetchone()


def clean(value, limit=160):
    return str(value or "").strip()[:limit]


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'self'"
    return response


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "app": "EcoLoop"})


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name, email = clean(data.get("name"), 80), clean(data.get("email"), 180).lower()
    password, college = str(data.get("password") or ""), clean(data.get("college"), 140)
    if not all([name, email, password, college]): return fail("Please complete every field.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email): return fail("Enter a valid email address.")
    if len(password) < 8: return fail("Password must contain at least 8 characters.")
    if len(password) > 128: return fail("Password is too long.")
    db = get_db()
    try:
        cur = db.execute("INSERT INTO users(name,email,password,college) VALUES(?,?,?,?)", (name,email,generate_password_hash(password),college))
        db.commit()
        session.clear(); session["user_id"] = cur.lastrowid
        return jsonify({"message":"Account created.","user":dict(current_user_row())}), 201
    except sqlite3.IntegrityError:
        return fail("An account with this email already exists.", 409)


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email, password = clean(data.get("email"),180).lower(), str(data.get("password") or "")
    user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not check_password_hash(user["password"], password): return fail("Email or password is incorrect.", 401)
    session.clear(); session["user_id"] = user["id"]
    return jsonify({"message":"Welcome back.","user":dict(current_user_row())})


@app.post("/api/logout")
@login_required
def logout():
    session.clear(); return jsonify({"message":"You are logged out."})


@app.get("/api/me")
@login_required
def me():
    user = current_user_row()
    if not user: session.clear(); return fail("Account not found.", 404)
    return jsonify(dict(user))


@app.put("/api/profile")
@login_required
def update_profile():
    data = request.get_json(silent=True) or {}
    name, college, bio = clean(data.get("name"),80), clean(data.get("college"),140), clean(data.get("bio"),500)
    if not name or not college: return fail("Name and college are required.")
    db = get_db(); db.execute("UPDATE users SET name=?,college=?,bio=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (name,college,bio,session["user_id"]))
    db.commit(); return jsonify({"message":"Profile updated.","user":dict(current_user_row())})


@app.put("/api/password")
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    old, new = str(data.get("current_password") or ""), str(data.get("new_password") or "")
    user = get_db().execute("SELECT password FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if not user or not check_password_hash(user["password"], old): return fail("Current password is incorrect.", 401)
    if len(new) < 8 or len(new) > 128: return fail("New password must be 8–128 characters.")
    db=get_db(); db.execute("UPDATE users SET password=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (generate_password_hash(new),session["user_id"])); db.commit()
    return jsonify({"message":"Password changed successfully."})


@app.get("/api/listings")
def get_listings():
    search = clean(request.args.get("q"),100)
    category = clean(request.args.get("category"),40)
    college = clean(request.args.get("college"),140)
    sql = """SELECT l.*,u.name AS owner_name,u.college AS owner_college
             FROM listings l JOIN users u ON l.user_id=u.id WHERE l.status='available'"""
    args=[]
    if search:
        sql += " AND (l.title LIKE ? OR l.description LIKE ? OR l.category LIKE ?)"
        args += [f"%{search}%"]*3
    if category and category != "All": sql += " AND l.category=?"; args.append(category)
    if college: sql += " AND u.college=?"; args.append(college)
    sql += " ORDER BY l.id DESC LIMIT 150"
    return jsonify([dict(r) for r in get_db().execute(sql,args).fetchall()])


@app.post("/api/listings")
@login_required
def add_listing():
    data=request.get_json(silent=True) or {}
    title,desc=clean(data.get("title"),100),clean(data.get("description"),700)
    category,condition=clean(data.get("category"),40),clean(data.get("condition"),30)
    if not title or category not in CATEGORIES or condition not in CONDITIONS: return fail("Check the title, category and condition.")
    db=get_db(); cur=db.execute("INSERT INTO listings(user_id,title,description,category,condition) VALUES(?,?,?,?,?)",(session["user_id"],title,desc,category,condition)); db.commit()
    return jsonify({"message":"Your item is now listed.","id":cur.lastrowid}),201


@app.put("/api/listings/<int:listing_id>")
@login_required
def edit_listing(listing_id):
    data=request.get_json(silent=True) or {}; db=get_db()
    item=db.execute("SELECT * FROM listings WHERE id=? AND user_id=?",(listing_id,session["user_id"])).fetchone()
    if not item: return fail("Listing not found.",404)
    title=clean(data.get("title",item["title"]),100); desc=clean(data.get("description",item["description"]),700)
    category=clean(data.get("category",item["category"]),40); condition=clean(data.get("condition",item["condition"]),30)
    if not title or category not in CATEGORIES or condition not in CONDITIONS: return fail("Check the title, category and condition.")
    db.execute("UPDATE listings SET title=?,description=?,category=?,condition=? WHERE id=?",(title,desc,category,condition,listing_id)); db.commit()
    return jsonify({"message":"Listing updated."})


@app.delete("/api/listings/<int:listing_id>")
@login_required
def delete_listing(listing_id):
    db=get_db(); item=db.execute("SELECT id FROM listings WHERE id=? AND user_id=?",(listing_id,session["user_id"])).fetchone()
    if not item: return fail("Listing not found.",404)
    db.execute("DELETE FROM exchanges WHERE listing_id=?",(listing_id,)); db.execute("DELETE FROM listings WHERE id=?",(listing_id,)); db.commit()
    return jsonify({"message":"Listing deleted."})


@app.get("/api/my-listings")
@login_required
def my_listings():
    rows=get_db().execute("SELECT * FROM listings WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/exchanges")
@login_required
def request_exchange():
    data=request.get_json(silent=True) or {}; listing_id=data.get("listing_id")
    if not isinstance(listing_id,int): return fail("A valid listing is required.")
    db=get_db(); item=db.execute("SELECT * FROM listings WHERE id=? AND status='available'",(listing_id,)).fetchone()
    if not item: return fail("This item is no longer available.",404)
    uid=session["user_id"]
    if uid==item["user_id"]: return fail("You cannot request your own listing.")
    exists=db.execute("SELECT id FROM exchanges WHERE listing_id=? AND requester_id=? AND status IN ('pending','accepted')",(listing_id,uid)).fetchone()
    if exists: return fail("You already have an active request for this item.",409)
    db.execute("INSERT INTO exchanges(listing_id,requester_id,owner_id) VALUES(?,?,?)",(listing_id,uid,item["user_id"])); db.commit()
    return jsonify({"message":"Exchange request sent."}),201


@app.get("/api/exchanges")
@login_required
def my_exchanges():
    rows=get_db().execute("""SELECT e.*,l.title,l.category,l.condition,
        requester.name AS requester_name, requester.college AS requester_college,
        owner.name AS owner_name, owner.college AS owner_college
        FROM exchanges e JOIN listings l ON e.listing_id=l.id
        JOIN users requester ON e.requester_id=requester.id
        JOIN users owner ON e.owner_id=owner.id
        WHERE e.requester_id=? OR e.owner_id=? ORDER BY e.id DESC""",(session["user_id"],session["user_id"])).fetchall()
    return jsonify([dict(r) for r in rows])


@app.put("/api/exchanges/<int:exchange_id>")
@login_required
def update_exchange(exchange_id):
    data=request.get_json(silent=True) or {}; status=data.get("status"); uid=session["user_id"]; db=get_db()
    item=db.execute("SELECT * FROM exchanges WHERE id=?",(exchange_id,)).fetchone()
    if not item: return fail("Exchange request not found.",404)
    if status in ("accepted","rejected"):
        if item["owner_id"]!=uid or item["status"]!="pending": return fail("Only the item owner can decide a pending request.",403)
        if status=="accepted":
            db.execute("UPDATE listings SET status='exchanged' WHERE id=?",(item["listing_id"],))
            db.execute("UPDATE exchanges SET status='rejected' WHERE listing_id=? AND id!=? AND status='pending'",(item["listing_id"],exchange_id))
        db.execute("UPDATE exchanges SET status=? WHERE id=?",(status,exchange_id))
    elif status=="completed":
        if uid not in (item["owner_id"],item["requester_id"]) or item["status"]!="accepted": return fail("Only participants can complete an accepted exchange.",403)
        db.execute("UPDATE exchanges SET status='completed' WHERE id=?",(exchange_id,))
    else: return fail("Unsupported exchange status.")
    db.commit(); return jsonify({"message":f"Exchange {status}."})


@app.get("/api/colleges")
def colleges():
    rows=get_db().execute("""SELECT u.college,COUNT(DISTINCT u.id) AS members,
        COUNT(DISTINCT CASE WHEN l.status='available' THEN l.id END) AS available_items
        FROM users u LEFT JOIN listings l ON l.user_id=u.id
        GROUP BY u.college ORDER BY members DESC, u.college COLLATE NOCASE LIMIT 100""").fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/dashboard")
@login_required
def dashboard():
    db=get_db(); uid=session["user_id"]
    own=db.execute("SELECT COUNT(*) FROM listings WHERE user_id=?",(uid,)).fetchone()[0]
    shared=db.execute("SELECT COUNT(*) FROM exchanges WHERE owner_id=? AND status IN ('accepted','completed')",(uid,)).fetchone()[0]
    received=db.execute("SELECT COUNT(*) FROM exchanges WHERE requester_id=? AND status IN ('accepted','completed')",(uid,)).fetchone()[0]
    completed=db.execute("SELECT COUNT(*) FROM exchanges WHERE (owner_id=? OR requester_id=?) AND status='completed'",(uid,uid)).fetchone()[0]
    people=db.execute("SELECT COUNT(DISTINCT requester_id) FROM exchanges WHERE owner_id=? AND status IN ('accepted','completed')",(uid,)).fetchone()[0]
    total=db.execute("SELECT COUNT(*) FROM listings WHERE status='available'").fetchone()[0]
    # Illustrative estimate, not a measured environmental result.
    return jsonify({"total_listings":own,"completed_exchanges":shared+received,"items_shared_by_you":shared,"people_impacted":people,"estimated_co2_saved_kg":round((shared+received)*2.0,1),"completed_by_you":completed,"marketplace_items":total})


@app.get("/api/platform-stats")
def platform_stats():
    db=get_db()
    return jsonify({"members":db.execute("SELECT COUNT(*) FROM users").fetchone()[0],"available_items":db.execute("SELECT COUNT(*) FROM listings WHERE status='available'").fetchone()[0],"completed_exchanges":db.execute("SELECT COUNT(*) FROM exchanges WHERE status='completed'").fetchone()[0],"colleges":db.execute("SELECT COUNT(DISTINCT college) FROM users").fetchone()[0]})


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith('/api/'): return jsonify({"error":"Endpoint not found."}),404
    return render_template('index.html'),404


@app.errorhandler(413)
def too_large(_e): return jsonify({"error":"Request is too large."}),413


init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)), debug=os.environ.get("FLASK_DEBUG","0")=="1")
