import os
import re
import sqlite3
from collections import Counter
from datetime import date
from urllib.parse import urlparse

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from auth import (
    current_user,
    hash_password,
    login_required,
    login_user,
    logout_user,
    verify_password,
)
from fraud import score_claim
from user_prefs import DEFAULT_PREFS, ensure_user_prefs, get_user_prefs, save_user_prefs

DATABASE = os.path.join(os.path.dirname(__file__), "instance", "claimshield.db")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id TEXT NOT NULL,
            amount REAL NOT NULL,
            diagnosis TEXT NOT NULL,
            treatment TEXT NOT NULL,
            service_date TEXT NOT NULL,
            fraud_score REAL,
            risk_level TEXT,
            explanation TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )
    conn.commit()
    conn.close()
    _migrate_claims_columns()
    _migrate_user_prefs()
    _seed_demo_user()


def _migrate_user_prefs():
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS user_prefs (
            user_id INTEGER PRIMARY KEY,
            theme TEXT NOT NULL DEFAULT 'dark',
            accent TEXT NOT NULL DEFAULT 'cyan',
            compact INTEGER NOT NULL DEFAULT 0,
            default_member_id TEXT NOT NULL DEFAULT '',
            safe_threshold INTEGER NOT NULL DEFAULT 40,
            high_threshold INTEGER NOT NULL DEFAULT 70,
            dashboard_filter TEXT NOT NULL DEFAULT 'all',
            animations INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )
    conn.commit()
    conn.close()


def _get_prefs_for_session() -> dict:
    uid = session.get("user_id")
    if uid is None:
        return dict(DEFAULT_PREFS)
    conn = get_db()
    prefs = ensure_user_prefs(conn, uid)
    conn.close()
    return prefs


def _claim_stats(claims) -> dict:
    if not claims:
        return {
            "total": 0,
            "flagged": 0,
            "safe": 0,
            "avg_score": 0,
            "total_amount": 0.0,
            "highest_score": 0,
        }
    scores = [int(c["fraud_score"] or 0) for c in claims]
    return {
        "total": len(claims),
        "flagged": sum(
            1 for c in claims if (c["risk_level"] or "") in ("Suspicious", "High Risk")
        ),
        "safe": sum(1 for c in claims if (c["risk_level"] or "") == "Safe"),
        "avg_score": round(sum(scores) / len(scores)),
        "total_amount": sum(float(c["amount"]) for c in claims),
        "highest_score": max(scores),
    }


def _migrate_claims_columns():
    conn = get_db()
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(claims)")}
    alters = []
    if "fraud_score" not in cols:
        alters.append("ALTER TABLE claims ADD COLUMN fraud_score REAL")
    if "risk_level" not in cols:
        alters.append("ALTER TABLE claims ADD COLUMN risk_level TEXT")
    if "explanation" not in cols:
        alters.append("ALTER TABLE claims ADD COLUMN explanation TEXT")
    for sql in alters:
        conn.execute(sql)
    conn.commit()
    conn.close()


def _seed_demo_user():
    conn = get_db()
    row = conn.execute(
        "SELECT id FROM users WHERE email = ?", ("demo@claimshield.com",)
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            ("demo@claimshield.com", hash_password("demo123")),
        )
        conn.commit()
    conn.close()


def _safe_next_url(target: str | None) -> str:
    if not target:
        return url_for("index")
    ref = urlparse(target)
    if ref.scheme or ref.netloc:
        return url_for("index")
    return target


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-claimshield-change-me")


@app.context_processor
def inject_user():
    prefs = _get_prefs_for_session()
    return {"current_user": current_user(), "prefs": prefs}


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        if session.get("user_id") is None:
            flash("Please sign in to submit a medical claim.", "error")
            return redirect(url_for("login", next=url_for("index")))

        member_id = (request.form.get("member_id") or "").strip()
        amount_raw = (request.form.get("amount") or "").strip()
        diagnosis = (request.form.get("diagnosis") or "").strip()
        treatment = (request.form.get("treatment") or "").strip()
        service_date = (request.form.get("service_date") or "").strip()

        errors = []
        if not member_id:
            errors.append("Member ID is required.")
        try:
            amount = float(amount_raw)
            if amount < 0:
                errors.append("Amount must be zero or positive.")
        except ValueError:
            errors.append("Amount must be a number.")
        if not diagnosis:
            errors.append("Diagnosis is required.")
        if not treatment:
            errors.append("Treatment / procedure is required.")
        if not service_date:
            errors.append("Service date is required.")
        else:
            try:
                date.fromisoformat(service_date)
            except ValueError:
                errors.append("Service date must be YYYY-MM-DD.")

        if errors:
            for msg in errors:
                flash(msg, "error")
            return render_template("index.html", form=request.form), 400

        conn = get_db()
        prefs = get_user_prefs(conn, session["user_id"])
        fraud_score, risk_level, explanation = score_claim(
            conn,
            member_id,
            amount,
            diagnosis,
            treatment,
            service_date,
            safe_threshold=prefs["safe_threshold"],
            high_threshold=prefs["high_threshold"],
        )
        cur = conn.execute(
            """
            INSERT INTO claims (
                member_id, amount, diagnosis, treatment, service_date,
                fraud_score, risk_level, explanation
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                member_id,
                amount,
                diagnosis,
                treatment,
                service_date,
                fraud_score,
                risk_level,
                explanation,
            ),
        )
        claim_id = cur.lastrowid
        conn.commit()
        conn.close()
        return redirect(url_for("claim_result", claim_id=claim_id))

    stats = None
    recent = []
    if session.get("user_id"):
        conn = get_db()
        recent = conn.execute(
            "SELECT * FROM claims ORDER BY id DESC LIMIT 5"
        ).fetchall()
        stats = _claim_stats(
            conn.execute("SELECT * FROM claims").fetchall()
        )
        conn.close()

    return render_template("index.html", stats=stats, recent=recent)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))

    next_url = _safe_next_url(request.args.get("next") or request.form.get("next"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not EMAIL_RE.match(email):
            flash("Enter a valid email address.", "error")
            return render_template("login.html", email=email, next=next_url), 400

        conn = get_db()
        user = conn.execute(
            "SELECT id, email, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if user is None or not verify_password(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html", email=email, next=next_url), 401

        login_user(user["id"], user["email"])
        conn = get_db()
        ensure_user_prefs(conn, user["id"])
        conn.close()
        flash("Signed in successfully.", "success")
        return redirect(next_url)

    return render_template("login.html", next=next_url)


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))

    next_url = _safe_next_url(request.args.get("next") or request.form.get("next"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not EMAIL_RE.match(email):
            flash("Enter a valid email address.", "error")
            return render_template("register.html", email=email, next=next_url), 400
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return render_template("register.html", email=email, next=next_url), 400

        conn = get_db()
        exists = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if exists:
            conn.close()
            flash("An account with that email already exists.", "error")
            return render_template("register.html", email=email, next=next_url), 409

        cur = conn.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email, hash_password(password)),
        )
        user_id = cur.lastrowid
        conn.commit()
        conn.close()

        login_user(user_id, email)
        conn = get_db()
        ensure_user_prefs(conn, user_id)
        conn.close()
        flash("Account created. You can submit claims now.", "success")
        return redirect(next_url)

    return render_template("register.html", next=next_url)


@app.route("/logout")
def logout():
    logout_user()
    flash("Signed out.", "success")
    return redirect(url_for("index"))


@app.route("/claim/<int:claim_id>")
@login_required
def claim_result(claim_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    conn.close()
    if row is None:
        abort(404)
    return render_template("result.html", claim=row, prefs=_get_prefs_for_session())


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    conn = get_db()
    if request.method == "POST":
        prefs = save_user_prefs(
            conn,
            session["user_id"],
            {
                "theme": request.form.get("theme"),
                "accent": request.form.get("accent"),
                "compact": request.form.get("compact") == "on",
                "default_member_id": request.form.get("default_member_id"),
                "safe_threshold": request.form.get("safe_threshold"),
                "high_threshold": request.form.get("high_threshold"),
                "dashboard_filter": request.form.get("dashboard_filter"),
                "animations": request.form.get("animations") == "on",
            },
        )
        conn.close()
        flash("Preferences saved.", "success")
        return redirect(url_for("settings"))

    prefs = ensure_user_prefs(conn, session["user_id"])
    conn.close()
    return render_template("settings.html", prefs=prefs)


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    claims = conn.execute("SELECT * FROM claims ORDER BY id DESC").fetchall()
    conn.close()

    flagged = [
        c
        for c in claims
        if (c["risk_level"] or "") in ("Suspicious", "High Risk")
    ]

    levels = [c["risk_level"] or "Unknown" for c in claims]
    rc = Counter(levels)
    chart_risk = {"labels": list(rc.keys()), "counts": list(rc.values())}

    subset = sorted(claims[:20], key=lambda r: r["id"])
    chart_scores = {
        "labels": [f"#{r['id']}" for r in subset],
        "scores": [int(r["fraud_score"] or 0) for r in subset],
    }

    stats = _claim_stats(claims)

    return render_template(
        "dashboard.html",
        claims=claims,
        flagged=flagged,
        chart_risk=chart_risk,
        chart_scores=chart_scores,
        stats=stats,
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
