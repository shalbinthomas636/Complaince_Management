# CivicCare — User Management Starter

A complete starter for **user registration, login, logout and profile management**.
It uses Flask (Python) for the backend, MySQL for data storage, and HTML/CSS/JavaScript for the frontend. It is designed so a teammate can later connect a complaint-registration module.

## 1. Requirements
- Python 3.10 or newer
- WampServer with MySQL running
- A browser and VS Code

## 2. Create the database using WampServer
1. Start WampServer and wait for its tray icon to become green.
2. Open `http://localhost/phpmyadmin`.
3. Sign in using your local MySQL credentials (commonly user `root`, blank password on a default local installation).
4. Open the **Import** tab.
5. Choose `database/schema.sql` and click **Import**.
6. Confirm that database `user_management` and table `users` exist.

If your MySQL root account has a password, update the password part of `DATABASE_URL` in `.env`.

## 3. Set up and run the Python backend
Open this project folder in VS Code. In the VS Code terminal, run:

### Windows PowerShell
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`. Example for default local WampServer:
```env
SECRET_KEY=put-a-long-random-secret-here
DATABASE_URL=mysql+pymysql://root:@127.0.0.1:3306/user_management
COOKIE_SECURE=false
```
If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again.

Start the app:
```powershell
python app.py
```
Open **http://127.0.0.1:5000**. Do not open the HTML files directly from File Explorer; Flask serves them and the browser needs the same-origin backend.

Check database connection at `http://127.0.0.1:5000/health`. It should show `{"database":"connected","status":"ok"}`.

## 4. Test
1. Open `/register` and create a test account.
2. The app automatically signs the new user in and opens `/profile`.
3. Log out and sign in at `/login`.
4. Edit the name or phone number and save.
5. Try a wrong password and a duplicate email to see validation messages.

Passwords are stored as salted password hashes, not plain text. Login state is held in a signed server-side session cookie. This starter is for local development; before production deployment, use HTTPS, a strong secret key, secure cookie settings, database least-privilege credentials, rate limiting, email verification and password reset.

## 5. How frontend connects to backend
The browser JavaScript in `static/js/app.js` uses `fetch()` to call Flask endpoints:
- `POST /api/register` — creates an account
- `POST /api/login` — verifies credentials
- `GET /api/profile` — returns the signed-in user's profile
- `PUT /api/profile` — updates name and phone
- `POST /api/logout` — clears the login session
- `GET /api/csrf` — provides a CSRF token used by state-changing requests

Because Flask serves the frontend and API from `127.0.0.1:5000`, no separate CORS configuration is needed.

## 6. Integration with your teammate's complaint module
Agree on the same database and authentication approach before merging. The signed-in user's identity is available on the backend through `session["user_id"]`. Your teammate should protect complaint endpoints with the same session-based login check and use the authenticated `user_id` on the server when saving a complaint. Do **not** trust a `user_id` sent by the browser.

Suggested complaint table:
```sql
CREATE TABLE complaints (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  subject VARCHAR(200) NOT NULL,
  description TEXT NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'Pending',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_complaint_user FOREIGN KEY (user_id) REFERENCES users(id)
);
```

The profile page currently links to `/complaints`. Your teammate can add a Flask route such as `@app.get("/complaints")` and a complaint template, or provide an API and frontend route. If they build a separate Python app, agree on a shared authentication method first; do not simply share the MySQL password or accept a user ID as proof of login.

## Project structure
```text
user_management_complaint_portal/
├── app.py
├── requirements.txt
├── .env.example
├── database/schema.sql
├── templates/
│   ├── login.html
│   ├── register.html
│   └── profile.html
└── static/
    ├── css/style.css
    └── js/app.js
```
