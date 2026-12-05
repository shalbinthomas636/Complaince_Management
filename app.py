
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
