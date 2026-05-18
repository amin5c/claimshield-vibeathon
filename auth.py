"""Session-based email login helpers."""

from __future__ import annotations

from functools import wraps

from flask import flash, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    return check_password_hash(stored_hash, password)


def login_user(user_id: int, email: str) -> None:
    session.clear()
    session["user_id"] = user_id
    session["user_email"] = email


def logout_user() -> None:
    session.clear()


def current_user() -> dict | None:
    uid = session.get("user_id")
    if uid is None:
        return None
    return {"id": uid, "email": session.get("user_email", "")}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            flash("Please sign in to continue.", "error")
            return redirect(url_for("login", next=request.url))
        return view(*args, **kwargs)

    return wrapped
