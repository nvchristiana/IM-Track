import os, sqlite3
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ganti-di-produksi")
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "imtrack.db")
STEPS = ["Diajukan", "Diverifikasi", "Sedang Dikemas", "Siap Diambil"]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()

def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, emp_id TEXT UNIQUE, name TEXT, role TEXT, pw TEXT);
    CREATE TABLE IF NOT EXISTS items(kode TEXT PRIMARY KEY, nama TEXT, kategori TEXT, stok INTEGER, rak TEXT);
    CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, user_id INTEGER, created TEXT, status TEXT,
        titik TEXT DEFAULT 'Counter Gudang', estimasi TEXT, catatan TEXT, deducted INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS request_items(req_id INTEGER, kode TEXT, qty INTEGER);""")
    if not c.execute("SELECT 1 FROM users").fetchone():
        c.executemany("INSERT INTO users(emp_id,name,role,pw) VALUES(?,?,?,?)", [
            ("HO-0017", "Robby Kurniawan", "ho", generate_password_hash("password")),
            ("ADM-0003", "Budi Santoso", "admin", generate_password_hash("password"))])
        c.executemany("INSERT INTO items VALUES(?,?,?,?,?)", [
            ("BRG-001", "Kertas A4 80gsm", "ATK", 120, "A-01-02"),
            ("BRG-002", "Tinta Printer Hitam", "ATK", 34, "A-02-01"),
            ("BRG-003", "Label Harga", "Kemasan", 8, "B-01-04"),
            ("BRG-004", "Plastik Kemas M", "Kemasan", 250, "B-03-01"),
            ("BRG-005", "Nota Kontan", "ATK", 0, "A-03-05"),
            ("BRG-006", "Lakban Bening", "Kemasan", 76, "B-02-02")])
    c.commit()
    c.close()

def need(role):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if session.get("role") != role:
                return redirect(url_for("login"))
            return f(*a, **k)
        return w
    return deco

def stok_status(n):
    return "Habis" if n == 0 else ("Menipis" if n <= 10 else "Tersedia")
app.jinja_env.filters["stok_status"] = stok_status

@app.route("/")
def index():
    r = session.get("role")
    return redirect(url_for("katalog" if r == "ho" else "admin" if r == "admin" else "login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE emp_id=?", (request.form["emp_id"].strip(),)).fetchone()
        if u and u["role"] == request.form["role"] and check_password_hash(u["pw"], request.form["password"]):
            session.clear()
            session.update(uid=u["id"], name=u["name"], role=u["role"])
            return redirect(url_for("index"))
        flash("ID karyawan, password, atau role tidak sesuai.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------- Staf HO ----------
@app.route("/katalog")
@need("ho")
def katalog():
    q, kat = request.args.get("q", ""), request.args.get("kat", "")
    sql, p = "SELECT * FROM items WHERE (nama LIKE ? OR kode LIKE ?)", [f"%{q}%", f"%{q}%"]
    if kat:
        sql += " AND kategori=?"; p.append(kat)
    items = db().execute(sql + " ORDER BY kode", p).fetchall()
    all_ = db().execute("SELECT stok FROM items").fetchall()
    ring = dict(total=len(all_), menipis=sum(1 for i in all_ if stok_status(i["stok"]) == "Menipis"),
                habis=sum(1 for i in all_ if i["stok"] == 0))
    return render_template("katalog.html", items=items, ring=ring, q=q, kat=kat, cart=session.get("cart", {}))

@app.post("/cart/add/<kode>")
@need("ho")
def cart_add(kode):
    cart = session.get("cart", {})
    cart.setdefault(kode, 1)
    session["cart"] = cart
    return redirect(request.referrer or url_for("katalog"))

@app.post("/cart/del/<kode>")
@need("ho")
def cart_del(kode):
    cart = session.get("cart", {})
    cart.pop(kode, None)
    session["cart"] = cart
    return redirect(url_for("form"))

@app.route("/form")
@need("ho")
def form():
    cart = session.get("cart", {})
    rows = [dict(db().execute("SELECT * FROM items WHERE kode=?", (k,)).fetchone(), qty=v) for k, v in cart.items()]
    return render_template("form.html", rows=rows)

@app.post("/ajukan")
@need("ho")
def ajukan():
    cart = session.get("cart", {})
    if not cart:
        flash("Keranjang masih kosong.")
        return redirect(url_for("katalog"))
    ok = True
    for k in list(cart):
        stok = db().execute("SELECT stok FROM items WHERE kode=?", (k,)).fetchone()["stok"]
        try:
            qty = int(request.form.get("qty_" + k, 1))
        except ValueError:
            qty = 0
        cart[k] = max(1, min(qty, stok)) if stok else 1
        if qty < 1 or qty > stok:
            ok = False
    session["cart"] = cart
    if not ok:
        flash("Jumlah tidak boleh melebihi stok riil. Jumlah telah disesuaikan, silakan periksa lagi.")
        return redirect(url_for("form"))
    now = datetime.now()
    cur = db().execute("INSERT INTO requests(user_id,created,status,estimasi,catatan) VALUES(?,?,?,?,?)",
        (session["uid"], now.isoformat(), "Diajukan", (now + timedelta(minutes=15)).strftime("%H:%M"), request.form.get("catatan", "")))
    for k, v in cart.items():
        db().execute("INSERT INTO request_items VALUES(?,?,?)", (cur.lastrowid, k, v))
    db().commit()
    session["cart"] = {}
    return redirect(url_for("tiket", rid=cur.lastrowid))

def get_req(rid):
    r = db().execute("SELECT r.*, u.name FROM requests r JOIN users u ON u.id=r.user_id WHERE r.id=?", (rid,)).fetchone()
    it = db().execute("SELECT ri.qty, i.* FROM request_items ri JOIN items i ON i.kode=ri.kode WHERE ri.req_id=?", (rid,)).fetchall()
    return r, it

@app.route("/tiket/<int:rid>")
@need("ho")
def tiket(rid):
    r, it = get_req(rid)
    return render_template("tiket.html", r=r, it=it)

@app.route("/lacak/<int:rid>")
@need("ho")
def lacak(rid):
    r, it = get_req(rid)
    return render_template("lacak.html", r=r, it=it, steps=STEPS, idx=STEPS.index(r["status"]))

@app.route("/pesanan")
@need("ho")
def pesanan():
    rows = db().execute("""SELECT r.*, (SELECT COUNT(*) FROM request_items WHERE req_id=r.id) n
        FROM requests r WHERE user_id=? ORDER BY id DESC""", (session["uid"],)).fetchall()
    return render_template("pesanan.html", rows=rows)

# ---------- Admin Gudang ----------
@app.route("/admin")
@need("admin")
def admin():
    st = request.args.get("status", "")
    rows = db().execute("""SELECT r.*, u.name, (SELECT COUNT(*) FROM request_items WHERE req_id=r.id) n
        FROM requests r JOIN users u ON u.id=r.user_id ORDER BY id DESC""").fetchall()
    rows = [dict(r, telat=r["status"] != "Siap Diambil" and datetime.now() - datetime.fromisoformat(r["created"]) >= timedelta(minutes=10)) for r in rows]
    count = {s: sum(1 for r in rows if r["status"] == s) for s in STEPS}
    if st:
        rows = [r for r in rows if r["status"] == st]
    return render_template("admin.html", rows=rows, count=count, steps=STEPS, st=st)

@app.route("/admin/pesanan/<int:rid>", methods=["GET", "POST"])
@need("admin")
def admin_detail(rid):
    r, it = get_req(rid)
    if request.method == "POST":
        new = request.form["status"]
        if new == "Siap Diambil" and not r["deducted"]:
            for i in it:
                db().execute("UPDATE items SET stok=MAX(stok-?,0) WHERE kode=?", (i["qty"], i["kode"]))
            db().execute("UPDATE requests SET deducted=1 WHERE id=?", (rid,))
        db().execute("UPDATE requests SET status=?, titik=?, estimasi=? WHERE id=?",
                     (new, request.form["titik"], request.form["estimasi"], rid))
        db().commit()
        flash(f"Status #REQ-{rid:04d} diperbarui menjadi {new}.")
        return redirect(url_for("admin"))
    return render_template("admin_detail.html", r=r, it=it, steps=STEPS)

@app.route("/admin/stok", methods=["GET", "POST"])
@need("admin")
def admin_stok():
    if request.method == "POST":
        n = 0
        for i in db().execute("SELECT * FROM items").fetchall():
            try:
                fisik = int(request.form.get("fisik_" + i["kode"], i["stok"]))
            except ValueError:
                continue
            rak = request.form.get("rak_" + i["kode"], i["rak"]).strip() or i["rak"]
            if fisik != i["stok"] or rak != i["rak"]:
                db().execute("UPDATE items SET stok=?, rak=? WHERE kode=?", (max(fisik, 0), rak, i["kode"]))
                n += 1
        db().commit()
        flash(f"{n} barang diperbarui dan langsung tampil di katalog HO.")
        return redirect(url_for("admin_stok"))
    return render_template("admin_stok.html", items=db().execute("SELECT * FROM items ORDER BY kode").fetchall())

init_db()
if __name__ == "__main__":
    app.run(debug=True, port=5050)
