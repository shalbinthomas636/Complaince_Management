git import os
import secrets
import uuid
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Enum as SAEnum
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash


load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY", "change-this-development-secret"
)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:@127.0.0.1:3306/user_management",
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("COOKIE_SECURE", "false").lower() == "true"
)
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024


db = SQLAlchemy(app)


# Complaint attachment settings. Files are stored locally and are not exposed
# through a public static URL.
UPLOAD_FOLDER = os.path.join(app.root_path, "uploads")
ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png", "doc", "docx"}
MAX_FILE_SIZE = 5 * 1024 * 1024
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# -----------------------------------------------------------------------------
# EXISTING USERS TABLE: keep the original database column names unchanged.
# -----------------------------------------------------------------------------
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(25), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
    )


# -----------------------------------------------------------------------------
# NEW COMPLAINTS TABLE: field names match database/schema.sql.
# -----------------------------------------------------------------------------
class Complaint(db.Model):
    __tablename__ = "complaints"

    complaint_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            onupdate="CASCADE",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    complaint_title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    priority = db.Column(
        SAEnum("Low", "Medium", "High", name="complaint_priority"),
        nullable=False,
        default="Medium",
        server_default="Medium",
    )
    location = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=False)
    attachment = db.Column(db.String(255), nullable=True)
    status = db.Column(
        SAEnum(
            "Pending",
            "In Progress",
            "Resolved",
            "Rejected",
            name="complaint_status",
        ),
        nullable=False,
        default="Pending",
        server_default="Pending",
    )
    created_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
    )
    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
    )


# -----------------------------------------------------------------------------
# AUTHENTICATION HELPERS
# -----------------------------------------------------------------------------
def current_user():
    user_id = session.get("user_id")
    return db.session.get(User, user_id) if user_id else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            if request.path.startswith("/api/"):
                return jsonify(
                    {"success": False, "message": "Please log in first."}
                ), 401
            return redirect(url_for("login_page"))
        return fn(*args, **kwargs)

    return wrapper


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.before_request
def protect_state_changing_requests():
    """Check CSRF tokens for JSON APIs and HTML form POST requests."""
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None

    if request.path.startswith("/api/"):
        supplied = request.headers.get("X-CSRF-Token", "")
    elif request.path in ("/submit-complaint", "/logout"):
        supplied = request.form.get("_csrf_token", "")
    else:
        return None

    expected = session.get("csrf_token", "")
    if not expected or not secrets.compare_digest(supplied or "", expected):
        message = "Security token expired. Refresh the page and try again."
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "message": message}), 403
        flash(message, "error")
        return redirect(url_for("submit_complaint"))

    return None


def allowed_file(filename):
    return (
        bool(filename)
        and "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# -----------------------------------------------------------------------------
# EXISTING PAGE ROUTES
# -----------------------------------------------------------------------------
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


# -----------------------------------------------------------------------------
# EXISTING REGISTRATION API
# -----------------------------------------------------------------------------
@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("fullName", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))
    confirm = str(data.get("confirmPassword", ""))

    if not name or not email or not password:
        return jsonify(
            {"success": False, "message": "Name, email and password are required."}
        ), 400
    if len(name) > 100 or len(email) > 150 or len(phone) > 25:
        return jsonify(
            {"success": False, "message": "One or more fields are too long."}
        ), 400
    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify(
            {"success": False, "message": "Enter a valid email address."}
        ), 400
    if len(password) < 8:
        return jsonify(
            {"success": False, "message": "Password must contain at least 8 characters."}
        ), 400
    if password != confirm:
        return jsonify(
            {"success": False, "message": "Passwords do not match."}
        ), 400
    if User.query.filter_by(email=email).first():
        return jsonify(
            {"success": False, "message": "An account with this email already exists."}
        ), 409

    user = User(
        full_name=name,
        email=email,
        phone=phone or None,
        password_hash=generate_password_hash(password),
    )

    try:
        db.session.add(user)
        db.session.commit()
        session.clear()
        session["user_id"] = user.id
        session["full_name"] = user.full_name
        csrf_token()
        return jsonify(
            {
                "success": True,
                "message": "Account created successfully.",
                "redirect": "/profile",
            }
        ), 201
    except IntegrityError:
        db.session.rollback()
        return jsonify(
            {"success": False, "message": "An account with this email already exists."}
        ), 409
    except Exception:
        db.session.rollback()
        app.logger.exception("Registration failed")
        return jsonify(
            {"success": False, "message": "Unable to create account. Please try again."}
        ), 500


# -----------------------------------------------------------------------------
# EXISTING LOGIN API
# -----------------------------------------------------------------------------
@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify(
            {"success": False, "message": "Incorrect email or password."}
        ), 401

    session.clear()
    session["user_id"] = user.id
    session["full_name"] = user.full_name
    csrf_token()
    return jsonify(
        {
            "success": True,
            "message": "Login successful.",
            "redirect": "/profile",
        }
    )


# -----------------------------------------------------------------------------
# EXISTING PROFILE APIs
# -----------------------------------------------------------------------------
@app.get("/api/profile")
@login_required
def get_profile():
    user = current_user()
    return jsonify(
        {
            "success": True,
            "user": {
                "id": user.id,
                "fullName": user.full_name,
                "email": user.email,
                "phone": user.phone or "",
                "createdAt": user.created_at.isoformat() if user.created_at else "",
            },
        }
    )


@app.put("/api/profile")
@login_required
def update_profile():
    data = request.get_json(silent=True) or {}
    user = current_user()
    name = str(data.get("fullName", "")).strip()
    phone = str(data.get("phone", "")).strip()

    if not name or len(name) > 100:
        return jsonify(
            {
                "success": False,
                "message": "Enter a valid name (maximum 100 characters).",
            }
        ), 400
    if len(phone) > 25:
        return jsonify(
            {"success": False, "message": "Phone number cannot exceed 25 characters."}
        ), 400

    user.full_name = name
    user.phone = phone or None
    try:
        db.session.commit()
        session["full_name"] = user.full_name
        return jsonify({"success": True, "message": "Profile updated successfully."})
    except Exception:
        db.session.rollback()
        app.logger.exception("Profile update failed")
        return jsonify(
            {"success": False, "message": "Unable to update profile."}
        ), 500


# -----------------------------------------------------------------------------
# COMPLAINT SUBMISSION PAGE AND INSERT
# -----------------------------------------------------------------------------
@app.route("/submit-complaint", methods=["GET", "POST"])
@login_required
def submit_complaint():
    user = current_user()

    if request.method == "GET":
        return render_template(
            "submit_complaint.html",
            csrf=csrf_token(),
            user=user,
        )

    title = request.form.get("complaint_title", "").strip()
    category = request.form.get("category", "").strip()
    priority = request.form.get("priority", "").strip()
    location = request.form.get("location", "").strip()
    description = request.form.get("description", "").strip()

    valid_categories = {
        "Service Issue",
        "Technical Issue",
        "Billing Issue",
        "Product Issue",
        "Staff Behaviour",
        "Infrastructure",
        "Other",
    }

    if not title or len(title) > 200:
        flash("Please enter a valid complaint title.", "error")
        return redirect(url_for("submit_complaint"))
    if category not in valid_categories:
        flash("Please select a valid complaint category.", "error")
        return redirect(url_for("submit_complaint"))
    if priority not in {"Low", "Medium", "High"}:
        flash("Please select a valid priority.", "error")
        return redirect(url_for("submit_complaint"))
    if len(location) > 200:
        flash("Location cannot exceed 200 characters.", "error")
        return redirect(url_for("submit_complaint"))
    if len(description) < 20 or len(description) > 1000:
        flash("Description must contain between 20 and 1000 characters.", "error")
        return redirect(url_for("submit_complaint"))

    uploaded_file = request.files.get("attachment")
    filename = None
    saved_path = None

    if uploaded_file and uploaded_file.filename:
        if not allowed_file(uploaded_file.filename):
            flash("Only PDF, JPG, PNG, DOC and DOCX files are allowed.", "error")
            return redirect(url_for("submit_complaint"))

        uploaded_file.stream.seek(0, os.SEEK_END)
        file_size = uploaded_file.stream.tell()
        uploaded_file.stream.seek(0)

        if file_size > MAX_FILE_SIZE:
            flash("Attachment must not exceed 5 MB.", "error")
            return redirect(url_for("submit_complaint"))

        extension = uploaded_file.filename.rsplit(".", 1)[1].lower()
        filename = secure_filename(f"{uuid.uuid4().hex}.{extension}")

    try:
        if filename:
            saved_path = os.path.join(UPLOAD_FOLDER, filename)
            uploaded_file.save(saved_path)

        complaint = Complaint(
            user_id=user.id,
            complaint_title=title,
            category=category,
            priority=priority,
            location=location or None,
            description=description,
            attachment=filename,
            status="Pending",
        )

        db.session.add(complaint)
        db.session.commit()
        flash("Your complaint has been submitted successfully!", "success")

    except Exception:
        db.session.rollback()
        if saved_path and os.path.exists(saved_path):
            os.remove(saved_path)
        app.logger.exception("Complaint submission failed")
        flash("Unable to submit your complaint. Please try again.", "error")

    return redirect(url_for("submit_complaint"))


# Retain the old profile-page link for users who may still have it bookmarked.
@app.get("/complaints")
@login_required
def complaints_redirect():
    return redirect(url_for("submit_complaint"))


# -----------------------------------------------------------------------------
# LOGOUT ROUTES
# -----------------------------------------------------------------------------
@app.post("/logout")
@login_required
def logout_page():
    session.clear()
    return redirect(url_for("login_page"))


@app.post("/api/logout")
@login_required
def logout():
    session.clear()
    return jsonify({"success": True, "redirect": "/login"})


# -----------------------------------------------------------------------------
# UPLOAD SIZE ERROR
# -----------------------------------------------------------------------------
@app.errorhandler(413)
def file_too_large(error):
    if request.path == "/submit-complaint":
        flash("Uploaded file exceeds the allowed size of 5 MB.", "error")
        return redirect(url_for("submit_complaint"))
    return jsonify(
        {"success": False, "message": "Uploaded file exceeds the allowed size."}
    ), 413


# -----------------------------------------------------------------------------
# DATABASE HEALTH CHECK
# -----------------------------------------------------------------------------
@app.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"})
    except Exception:
        app.logger.exception("Database health check failed")
        return jsonify({"status": "error", "database": "not connected"}), 503


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
