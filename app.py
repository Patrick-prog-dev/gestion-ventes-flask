from flask import Flask, render_template, request, redirect, session, send_file
import sqlite3
from datetime import date
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

app = Flask(__name__)
app.secret_key = "secret_tp_cloud"

# ======================
# DATABASE
# ======================
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            total REAL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER,
            product TEXT,
            price REAL,
            quantity INTEGER,
            total REAL
        )
    """)

    conn.commit()
    conn.close()

init_db()

# ======================
# AUTHENTIFICATION
# ======================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username == "admin" and password == "admin123":
            session["user"] = username
            return redirect("/")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ======================
# DASHBOARD
# ======================
@app.route("/")
def index():
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    sales = conn.execute("SELECT * FROM sales ORDER BY id DESC").fetchall()
    total_global = conn.execute("SELECT SUM(total) FROM sales").fetchone()[0]
    conn.close()

    return render_template("index.html", sales=sales, total_global=total_global or 0)

# ======================
# AJOUT DE VENTE
# ======================
@app.route("/add", methods=["GET", "POST"])
def add():
    if "user" not in session:
        return redirect("/login")

    if request.method == "POST":
        products = request.form.getlist("product[]")
        prices = request.form.getlist("price[]")
        quantities = request.form.getlist("quantity[]")

        conn = get_db()
        total_sale = 0

        cur = conn.cursor()
        cur.execute(
            "INSERT INTO sales (date, total) VALUES (?, ?)",
            (date.today().isoformat(), 0)
        )
        sale_id = cur.lastrowid

        for p, pr, q in zip(products, prices, quantities):
            if not p or not pr or not q:
                continue

            pr = float(pr)
            q = int(q)
            t = pr * q
            total_sale += t

            conn.execute("""
                INSERT INTO sale_items (sale_id, product, price, quantity, total)
                VALUES (?, ?, ?, ?, ?)
            """, (sale_id, p, pr, q, t))

        conn.execute("UPDATE sales SET total=? WHERE id=?", (total_sale, sale_id))
        conn.commit()
        conn.close()

        return redirect("/")

    return render_template("add.html")

# ======================
# DETAIL VENTE
# ======================
@app.route("/sale/<int:id>")
def sale(id):
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    sale = conn.execute("SELECT * FROM sales WHERE id=?", (id,)).fetchone()
    items = conn.execute("SELECT * FROM sale_items WHERE sale_id=?", (id,)).fetchall()
    conn.close()

    return render_template("sale.html", sale=sale, items=items)

# ======================
# MODIFICATION
# ======================
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    if "user" not in session:
        return redirect("/login")

    conn = get_db()

    if request.method == "POST":
        products = request.form.getlist("product[]")
        prices = request.form.getlist("price[]")
        quantities = request.form.getlist("quantity[]")

        conn.execute("DELETE FROM sale_items WHERE sale_id=?", (id,))

        total_sale = 0
        for p, pr, q in zip(products, prices, quantities):
            if not p or not pr or not q:
                continue

            pr = float(pr)
            q = int(q)
            t = pr * q
            total_sale += t

            conn.execute("""
                INSERT INTO sale_items (sale_id, product, price, quantity, total)
                VALUES (?, ?, ?, ?, ?)
            """, (id, p, pr, q, t))

        conn.execute("UPDATE sales SET total=? WHERE id=?", (total_sale, id))
        conn.commit()
        conn.close()

        return redirect("/")

    sale = conn.execute("SELECT * FROM sales WHERE id=?", (id,)).fetchone()
    items = conn.execute("SELECT * FROM sale_items WHERE sale_id=?", (id,)).fetchall()
    conn.close()

    return render_template("edit.html", sale=sale, items=items)

# ======================
# SUPPRESSION
# ======================
@app.route("/delete/<int:id>")
def delete(id):
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    conn.execute("DELETE FROM sale_items WHERE sale_id=?", (id,))
    conn.execute("DELETE FROM sales WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/")

# ======================
# STATISTIQUES
# ======================
@app.route("/stats")
def stats():
    if "user" not in session:
        return redirect("/login")

    conn = get_db()

    ventes_raw = conn.execute("""
        SELECT date, SUM(total) as total
        FROM sales
        GROUP BY date
    """).fetchall()

    produits_raw = conn.execute("""
        SELECT product, SUM(quantity) as qte
        FROM sale_items
        GROUP BY product
        ORDER BY qte DESC
    """).fetchall()

    conn.close()

    # conversion Row -> dict
    ventes = [{"date": v["date"], "total": v["total"]} for v in ventes_raw]
    produits = [{"product": p["product"], "qte": p["qte"]} for p in produits_raw]

    return render_template("stats.html", ventes=ventes, produits=produits)

# ======================
# EXPORT PDF
# ======================
@app.route("/export/pdf")
def export_pdf():
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    sales = conn.execute("SELECT * FROM sales").fetchall()
    conn.close()

    c = canvas.Canvas("ventes.pdf", pagesize=A4)
    y = 800
    c.drawString(50, y, "Historique des ventes")

    y -= 30
    for s in sales:
        c.drawString(50, y, f"{s['date']} - {s['total']} FCFA")
        y -= 20
        if y < 50:
            c.showPage()
            y = 800

    c.save()
    return send_file("ventes.pdf", as_attachment=True)

# ======================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)


