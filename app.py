import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))
DB_PATH = os.path.join(BASE_DIR, "bazen.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS meritve (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                datum_cas TEXT NOT NULL,
                ph REAL,
                prosti_klor REAL,
                cya REAL,
                alkalnost REAL,
                temperatura REAL,
                dodano TEXT,
                opombe TEXT
            )
        """)


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        datum_cas = (request.form.get("datum_cas") or "").strip() or datetime.now().strftime("%Y-%m-%d %H:%M")

        def parse_float(val):
            return float(val.replace(",", ".")) if val and val.strip() else None

        ph = parse_float(request.form.get("ph"))
        prosti_klor = parse_float(request.form.get("prosti_klor"))
        cya = parse_float(request.form.get("cya"))
        alkalnost = parse_float(request.form.get("alkalnost"))
        temperatura = parse_float(request.form.get("temperatura"))
        dodano = (request.form.get("dodano") or "").strip()
        opombe = (request.form.get("opombe") or "").strip()

        with get_db() as conn:
            conn.execute("""
                INSERT INTO meritve
                (datum_cas, ph, prosti_klor, cya, alkalnost, temperatura, dodano, opombe)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (datum_cas, ph, prosti_klor, cya, alkalnost, temperatura, dodano, opombe))

        return redirect(url_for("index"))

    with get_db() as conn:
        vrstice = conn.execute("SELECT * FROM meritve ORDER BY datum_cas DESC, id DESC LIMIT 30").fetchall()

    return render_template("index.html", meritve=vrstice)


@app.route("/api/podatki")
def api_podatki():
    with get_db() as conn:
        vrstice = conn.execute("SELECT * FROM meritve ORDER BY datum_cas ASC, id ASC").fetchall()

    return jsonify([dict(row) for row in vrstice])


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
