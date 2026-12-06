# CivicCare – User Management and Complaint Submission

This project combines the existing registration, login and profile modules with a complaint submission page. It uses Flask, Flask-SQLAlchemy, MySQL (WampServer), HTML, CSS and JavaScript.

## 1. Project features

- User registration and login
- Password hashing
- Session-based authentication
- User profile viewing and editing
- CSRF protection for JSON API requests and complaint/logout forms
- Complaint submission linked to the signed-in user
- Complaint category, priority and location fields
- Optional supporting document upload (PDF, JPG, JPEG, PNG, DOC, DOCX; maximum 5 MB)
- New complaints receive the `Pending` status
- MySQL schema for the existing `users` table and new `complaints` table

The existing `users` table field names are preserved: `id`, `full_name`, `email`, `phone`, `password_hash`, and `created_at`.

## 2. Project structure

```text
user_management_complaint_portal/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── database/
│   └── schema.sql
├── templates/
│   ├── login.html
│   ├── register.html
│   ├── profile.html
│   └── submit_complaint.html
├── static/
│   ├── css/
│   │   ├── style.css
│   │   └── complaint.css
│   └── js/
│       ├── app.js
│       └── complaint.js
└── uploads/
    └── .gitkeep
```

## 3. Create or update the MySQL database

1. Start WampServer and make sure its MySQL service is running.
2. Open `http://localhost/phpmyadmin`.
3. Select the **Import** tab, choose `database/schema.sql`, and import it.
4. The script creates/retains the `user_management` database and original `users` table, then creates the `complaints` table with a foreign key to `users.id`.

If the `user_management` database and `users` table already exist, the `CREATE TABLE IF NOT EXISTS users` statement leaves the existing table unchanged. The new `complaints` table will be added if it does not already exist.

### Complaints table fields

| Field | Purpose |
|---|---|
| `complaint_id` | Unique complaint ID |
| `user_id` | References `users.id` |
| `complaint_title` | Complaint title |
| `category` | Complaint category |
| `priority` | Low, Medium or High |
| `location` | Optional incident location |
| `description` | Complaint details |
| `attachment` | Saved attachment filename, if provided |
| `status` | Pending, In Progress, Resolved or Rejected |
| `created_at` | Submission timestamp |
| `updated_at` | Last update timestamp |

Do not run `db.create_all()` for this project. Create the tables through `database/schema.sql` so the schema is explicit and the original user table is preserved.

## 4. Set up Python in Windows / VS Code

Open the extracted `user_management_complaint_portal` folder in VS Code. Open its terminal and run:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks environment activation, run this in the same terminal and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

## 5. Configure `.env`

Open the newly created `.env` file. Generate a private secret key:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Paste the generated value into `SECRET_KEY`. For a default local WampServer MySQL setup with username `root`, blank password and port `3306`, use:

```env
SECRET_KEY=PASTE_YOUR_GENERATED_SECRET_HERE
DATABASE_URL=mysql+pymysql://root:@127.0.0.1:3306/user_management
COOKIE_SECURE=false
```

If your MySQL `root` account has a password or uses a different port, update `DATABASE_URL` accordingly. Do not commit `.env`; it is excluded by `.gitignore`.

## 6. Run the application

Make sure WampServer MySQL is running, then run:

```powershell
python app.py
```

Open these pages in the browser:

| Page | URL |
|---|---|
| Login | `http://127.0.0.1:5000/login` |
| Registration | `http://127.0.0.1:5000/register` |
| User profile | `http://127.0.0.1:5000/profile` |
| Complaint submission | `http://127.0.0.1:5000/submit-complaint` |
| Database health check | `http://127.0.0.1:5000/health` |

The complaint page requires a logged-in user. Register or log in first.

## 7. Complaint submission workflow

1. A user registers or logs in.
2. Flask stores the authenticated `users.id` in `session["user_id"]`.
3. The user opens `/submit-complaint`.
4. The form collects title, category, priority, optional location, description and optional attachment.
5. Flask validates the form and saves the complaint using the ID from the authenticated session. It does not accept a `user_id` from the browser.
6. The complaint is stored in `complaints` with the default status `Pending`.
7. The user sees a success or error flash message.

The profile page's “Register a complaint” link opens the complaint submission page. The “My Complaints” item is reserved for the next module and is not implemented in this package yet.

## 8. Verify complaint records

In phpMyAdmin, select `user_management`, open the SQL tab and run:

```sql
SELECT
    c.complaint_id,
    u.full_name,
    u.email,
    c.complaint_title,
    c.category,
    c.priority,
    c.status,
    c.created_at
FROM complaints AS c
INNER JOIN users AS u ON u.id = c.user_id
ORDER BY c.complaint_id DESC;
```

## 9. Notes

- Uploaded documents are stored in the local `uploads/` folder and are not exposed as public static files.
- The current upload validation checks the file extension and size. Before production deployment, add file-content/type verification, virus scanning as appropriate, and authenticated download handling.
- This project is for local development. Before production, use HTTPS, a private secret key, secure cookies, restricted database credentials, rate limiting, and robust email/password recovery processes.
