<<<<<<< HEAD

import os
from flask import Flask, redirect, render_template, request, send_from_directory
from markupsafe import escape
from database import get_db_connection

app = Flask(__name__)

# Folders searched (in order) for complaint attachments. The filename stored in
# complaints.attachment is looked up in each of them. If your upload page saves
# files somewhere else, add that folder here - absolute paths work too, e.g.
# r"C:\wamp64\www\myproject\uploads"
UPLOAD_FOLDERS = [
    os.path.join(app.root_path, "uploads"),
    os.path.join(app.root_path, "static", "uploads"),
    os.path.join(app.root_path, "static", "attachments"),
    os.path.join(app.root_path, "static", "complaints"),
    os.path.join(app.root_path, "static"),
]


@app.route("/complaints")
def complaint_view():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            complaint_id AS id,
            complaint_title AS title,
            description,
            category,
            priority,
            status,
            location,
            attachment,
            created_at AS submitted_at
        FROM complaints
        ORDER BY created_at DESC
    """)

    complaints = cursor.fetchall()

    cursor.close()
    connection.close()

    stats = {
        "total": len(complaints),
        "pending": sum(c["status"] == "Pending" for c in complaints),
        "in_progress": sum(c["status"] == "In Progress" for c in complaints),
        "resolved": sum(c["status"] == "Resolved" for c in complaints),
        "rejected": sum(c["status"] == "Rejected" for c in complaints),
    }
    stats["rate"] = round(stats["resolved"] * 100 / stats["total"]) if stats["total"] else 0

    return render_template(
        "complaint_view.html",
        complaints=complaints,
        stats=stats
    )


def find_attachment(stored_name):
    """Return (folder, relative_path) of the stored attachment, or None."""
    name = (stored_name or "").replace("\\", "/").lstrip("/")
    candidates = [name, os.path.basename(name)]
    # also try without a leading folder such as "uploads/" or "static/uploads/"
    parts = name.split("/")
    candidates += ["/".join(parts[i:]) for i in range(1, len(parts))]
    for folder in UPLOAD_FOLDERS:
        for rel in dict.fromkeys(candidates):
            full = os.path.normpath(os.path.join(folder, rel))
            if full.startswith(os.path.normpath(folder) + os.sep) and os.path.isfile(full):
                return folder, rel
    return None


@app.route("/attachments/<path:filename>")
def attachment(filename):
    """Serve a complaint attachment (add ?download=1 to force download)."""
    found = find_attachment(filename)
    if not found:
        tried = "<br>".join(UPLOAD_FOLDERS)
        return (
            "<h3>Attachment file not found</h3>"
            f"<p>Looked for <b>{escape(filename)}</b> in:</p><p>{escape(tried).replace('&lt;br&gt;', '<br>')}</p>"
            "<p>Put the file in one of these folders, or add its folder to "
            "<code>UPLOAD_FOLDERS</code> in app.py.</p>"
        ), 404
    folder, rel = found
    return send_from_directory(
        folder, rel, as_attachment=request.args.get("download") == "1"
    )


@app.route("/")
def home():
    return redirect("/complaints")


if __name__ == "__main__":
    app.run(debug=True)
=======
import os
import secrets
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-development-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:@127.0.0.1:3306/user_management"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "false").lower() == "true"

db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(25), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())


def current_user():
    user_id = session.get("user_id")
    return db.session.get(User, user_id) if user_id else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return jsonify({"success": False, "message": "Please log in first."}), 401
            return redirect(url_for("login_page"))
        return fn(*args, **kwargs)
    return wrapper


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.before_request
def protect_api_posts():
    # Protect state-changing API requests against cross-site request forgery.
    if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        supplied = request.headers.get("X-CSRF-Token", "")
        expected = session.get("csrf_token", "")
        if not expected or not secrets.compare_digest(supplied, expected):
            return jsonify({"success": False, "message": "Security token expired. Refresh the page and try again."}), 403


@app.get("/")
def home():
    return redirect(url_for("login_page"))


@app.get("/login")
def login_page():
    return render_template("login.html", csrf=csrf_token())


@app.get("/register")
def register_page():
    return render_template("register.html", csrf=csrf_token())


@app.get("/profile")
@login_required
def profile_page():
    return render_template("profile.html", csrf=csrf_token())


@app.get("/api/csrf")
def get_csrf():
    return jsonify({"csrfToken": csrf_token()})


@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("fullName", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))
    confirm = str(data.get("confirmPassword", ""))

    if not name or not email or not password:
        return jsonify({"success": False, "message": "Name, email and password are required."}), 400
    if len(name) > 100 or len(email) > 150:
        return jsonify({"success": False, "message": "One or more fields are too long."}), 400
    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"success": False, "message": "Enter a valid email address."}), 400
    if len(password) < 8:
        return jsonify({"success": False, "message": "Password must contain at least 8 characters."}), 400
    if password != confirm:
        return jsonify({"success": False, "message": "Passwords do not match."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"success": False, "message": "An account with this email already exists."}), 409

    user = User(full_name=name, email=email, phone=phone or None,
                password_hash=generate_password_hash(password))
    db.session.add(user)
    db.session.commit()
    session.clear()
    session["user_id"] = user.id
    csrf_token()
    return jsonify({"success": True, "message": "Account created successfully.", "redirect": "/profile"}), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"success": False, "message": "Incorrect email or password."}), 401

    session.clear()
    session["user_id"] = user.id
    csrf_token()
    return jsonify({"success": True, "message": "Login successful.", "redirect": "/profile"})


@app.get("/api/profile")
@login_required
def get_profile():
    user = current_user()
    return jsonify({"success": True, "user": {
        "id": user.id, "fullName": user.full_name, "email": user.email,
        "phone": user.phone or "", "createdAt": user.created_at.isoformat() if user.created_at else ""
    }})


@app.put("/api/profile")
@login_required
def update_profile():
    data = request.get_json(silent=True) or {}
    user = current_user()
    name = str(data.get("fullName", "")).strip()
    phone = str(data.get("phone", "")).strip()
    if not name or len(name) > 100:
        return jsonify({"success": False, "message": "Enter a valid name (maximum 100 characters)."}), 400
    user.full_name = name
    user.phone = phone or None
    db.session.commit()
    return jsonify({"success": True, "message": "Profile updated successfully."})


@app.post("/api/logout")
@login_required
def logout():
    session.clear()
    return jsonify({"success": True, "redirect": "/login"})


@app.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"})
    except Exception:
        return jsonify({"status": "error", "database": "not connected"}), 503


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
>>>>>>> origin/main
