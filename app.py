import csv
import hmac
import io
import os
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, flash, jsonify, redirect, render_template, request, session, url_for

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "bazen.db"
app = Flask(__name__, template_folder=str(BASE_DIR / "templates"))
app.secret_key = os.environ.get("BAZEN_SECRET_KEY") or secrets.token_hex(32)

PH_MIN, PH_MAX = 7.0, 7.8
CHLORINE_MIN = 1.0


def get_db():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def init_db():
    with get_db() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("""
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
        connection.execute("CREATE INDEX IF NOT EXISTS idx_meritve_datum ON meritve(datum_cas DESC)")


def csrf_valid():
    expected = session.get("csrf_token", "")
    supplied = request.form.get("csrf_token", "")
    return bool(expected and supplied and hmac.compare_digest(expected, supplied))


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": session.setdefault("csrf_token", secrets.token_urlsafe(32))}


def parse_measurement(name, label, minimum, maximum):
    raw = request.form.get(name, "").strip().replace(",", ".")
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError as error:
        raise ValueError(f"{label}: vnesi številčno vrednost.") from error
    if not minimum <= value <= maximum:
        raise ValueError(f"{label}: vrednost mora biti med {minimum:g} in {maximum:g}.")
    return value


def status_for(value, kind, cya=None):
    if value is None:
        return {"label": "Ni izmerjeno", "tone": "neutral"}
    if kind == "ph":
        if PH_MIN <= value <= PH_MAX:
            return {"label": "V priporočenem območju", "tone": "good"}
        return {"label": "Zunaj priporočenega območja", "tone": "warn"}
    if kind == "chlorine":
        minimum = 2 if cya is not None and cya > 0 else CHLORINE_MIN
        if value >= minimum:
            return {"label": "Dosežen priporočeni minimum", "tone": "good"}
        return {"label": "Pod priporočenim minimumom", "tone": "warn"}
    return {"label": "Zabeleženo", "tone": "neutral"}


def dashboard_context():
    with get_db() as connection:
        measurements = connection.execute(
            "SELECT * FROM meritve ORDER BY datum_cas DESC, id DESC LIMIT 50"
        ).fetchall()
        total = connection.execute("SELECT COUNT(*) FROM meritve").fetchone()[0]

    latest = measurements[0] if measurements else None
    ph_status = status_for(latest["ph"], "ph") if latest else status_for(None, "ph")
    chlorine_status = (
        status_for(latest["prosti_klor"], "chlorine", latest["cya"])
        if latest else status_for(None, "chlorine")
    )
    core_measured = latest and latest["ph"] is not None and latest["prosti_klor"] is not None
    if not latest:
        overall = {"label": "Dodaj prvo meritev", "tone": "neutral"}
    elif core_measured and ph_status["tone"] == "good" and chlorine_status["tone"] == "good":
        overall = {"label": "Osnovni parametri so v območju", "tone": "good"}
    else:
        overall = {"label": "Preveri zadnje meritve", "tone": "warn"}

    return {
        "meritve": measurements,
        "latest": latest,
        "total": total,
        "ph_status": ph_status,
        "chlorine_status": chlorine_status,
        "overall": overall,
        "chlorine_min": 2 if latest and latest["cya"] is not None and latest["cya"] > 0 else CHLORINE_MIN,
        "now": datetime.now().strftime("%Y-%m-%dT%H:%M"),
    }


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        if not csrf_valid():
            return "Varnostni žeton ni veljaven. Osveži stran in poskusi znova.", 400
        try:
            raw_date = request.form.get("datum_cas", "").strip()
            datum_cas = (
                datetime.fromisoformat(raw_date).strftime("%Y-%m-%d %H:%M")
                if raw_date else datetime.now().strftime("%Y-%m-%d %H:%M")
            )
            values = {
                "ph": parse_measurement("ph", "pH", 0, 14),
                "prosti_klor": parse_measurement("prosti_klor", "Prosti klor", 0, 50),
                "cya": parse_measurement("cya", "CYA", 0, 300),
                "alkalnost": parse_measurement("alkalnost", "Alkalnost", 0, 1000),
                "temperatura": parse_measurement("temperatura", "Temperatura", -5, 60),
            }
            if all(value is None for value in values.values()):
                raise ValueError("Vnesi vsaj eno meritev, da lahko shranim zapis.")

            with get_db() as connection:
                connection.execute("""
                    INSERT INTO meritve
                    (datum_cas, ph, prosti_klor, cya, alkalnost, temperatura, dodano, opombe)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    datum_cas, values["ph"], values["prosti_klor"], values["cya"],
                    values["alkalnost"], values["temperatura"],
                    request.form.get("dodano", "").strip()[:300],
                    request.form.get("opombe", "").strip()[:1000],
                ))
            flash("Meritev shranjena. Podatki so zapisani v lokalno bazo.", "success")
            return redirect(url_for("index"))
        except ValueError as error:
            flash(str(error), "error")
        except (sqlite3.Error, OSError):
            app.logger.exception("Shranjevanje meritve ni uspelo")
            flash("Shranjevanje ni uspelo. Preveri prostor in dovoljenja za datoteko baze.", "error")

    context = dashboard_context()
    context["form_data"] = request.form.to_dict() if request.method == "POST" else {}
    return render_template("index.html", **context)


@app.post("/meritve/<int:measurement_id>/izbrisi")
def delete_measurement(measurement_id):
    if not csrf_valid():
        return "Varnostni žeton ni veljaven. Osveži stran in poskusi znova.", 400
    with get_db() as connection:
        cursor = connection.execute("DELETE FROM meritve WHERE id = ?", (measurement_id,))
    flash("Meritev je izbrisana." if cursor.rowcount else "Meritve ni bilo mogoče najti.",
          "success" if cursor.rowcount else "error")
    return redirect(url_for("index"))


@app.get("/api/podatki")
def api_podatki():
    with get_db() as connection:
        rows = connection.execute(
            "SELECT * FROM meritve ORDER BY datum_cas DESC, id DESC LIMIT 180"
        ).fetchall()
    return jsonify([dict(row) for row in reversed(rows)])


def safe_csv_cell(value):
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@app.get("/izvoz.csv")
def export_csv():
    with get_db() as connection:
        rows = connection.execute("SELECT * FROM meritve ORDER BY datum_cas ASC, id ASC").fetchall()
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["Datum in ura", "pH", "Prosti klor (mg/L)", "CYA (mg/L)",
                     "Alkalnost (mg/L)", "Temperatura (°C)", "Dodano", "Opombe"])
    for row in rows:
        writer.writerow([safe_csv_cell(value) for value in (
            row["datum_cas"], row["ph"], row["prosti_klor"], row["cya"], row["alkalnost"],
            row["temperatura"], row["dodano"] or "", row["opombe"] or "",
        )])
    filename = f"meritve-bazena-{datetime.now():%Y-%m-%d}.csv"
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
