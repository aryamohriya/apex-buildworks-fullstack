# Apex Buildworks — Construction Company Full-stack Website

A beginner-friendly college demonstration using the original Apex Buildworks design, customer authentication, project enquiries, portfolio/service management and a separate admin panel.

**Demo only:** use fictional accounts and project details. The website does not create real contracts, binding quotes, construction commitments or send email.

## Technology

- Frontend: HTML, CSS, JavaScript (small scripts for mobile menu, project filtering and process tabs).
- Backend: Python Flask and Jinja templates.
- Database: SQLite for local use, PostgreSQL for persistent hosted deployment.
- Authentication: hashed passwords, Flask sessions, role-based permissions and CSRF protection.

## 1. Run locally in VS Code (Windows)

1. Extract the ZIP into a folder named **Apex_Buildworks_Fullstack**.
2. Open that folder in VS Code.
3. Open **Terminal → New Terminal**. Type `dir` and check that `app.py`, `requirements.txt`, `setup.py`, `templates` and `static` are visible. The ZIP has these files at its root, so no second nested folder is needed.
4. Make sure Python 3.11 or newer is installed. Run these commands separately:

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup.py
.\.venv\Scripts\python.exe app.py
```

Setup prompts for an admin email (default: `admin@apex.local`) and a unique password of 10–128 characters. Password typing is hidden. The script creates a private `.env` file containing the settings and a random secret key. Keep it out of GitHub. Setup is needed only once.

Open:
- Customer website: http://127.0.0.1:5000/
- Admin panel sign-in: http://127.0.0.1:5000/admin/login

Do not use Live Server, as Flask must run the backend. Keep the terminal open. Stop the previous Pharmacy server with Ctrl+C if it is using port 5000. Restart Apex later with the last command only.

On macOS or Linux, create the environment with `python3 -m venv .venv` and replace the Windows Python executable with `.venv/bin/python`.

## 2. Try the complete flow

1. Browse Apex's services and the project portfolio.
2. Click Sign in → Sign up, and register with a fictional name and email.
3. Go to Start a project, choose a service and enter a fictional city, approximate sample budget and short description. Submit a demo enquiry.
4. Go to My enquiries. The request is now stored in the database with New status.
5. Sign out and visit the separate admin sign-in page. Enter the credentials from setup.
6. On the Dashboard, open Enquiries, choose a request, change its status and write a demo response.
7. As admin, add/edit/hide/restore portfolio projects and service listings. Changes appear on the customer site. View registered customers.
8. Sign out and sign back in as the customer. My enquiries now shows the updated status and admin response.
9. Test with a second fictional customer: they cannot view the first customer's enquiries.

## 3. Files

```text
Apex_Buildworks_Fullstack/
  app.py             Flask routes, database models and business logic
  setup.py           Local admin and secret configuration
  requirements.txt   Python dependencies
  .env.example       Example configuration (no real secrets)
  .gitignore         Exclude secrets and development files
  test_app.py        Automated full-workflow test
  README.md          Instructions
  templates/
    base.html
    home.html
    auth.html
    enquiries.html
    project.html
    admin.html
    error.html
  static/
    styles.css
    fullstack.css
    app.js
    assets/
```

The local SQLite database is created automatically in `instance/apex.db`. It has four models: User, Service, Project and Enquiry. The first startup seeds three illustrative projects, four services and one admin. Changing the admin variables after setup does not change an existing administrator in the database. To reset a disposable local demo, stop Flask and remove the database file only if you intend to delete all local records.

### Automated test

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_app
```

The test uses a temporary database and verifies registration, login, authorization, enquiry submission, customer isolation, admin updates, project/service changes and customer response visibility.

## 4. Deploy on Vercel after local testing

Vercel detects Flask from a top-level Flask instance in `app.py` and the dependency in `requirements.txt`. Serverless deployments need a persistent external database rather than a local SQLite file.

1. Create a **new GitHub repository**, e.g. `apex-buildworks-fullstack`, for this new version. Upload the extracted files and the full `static` and `templates` directories. Never upload `.env`, `.venv`, `instance` or database files.
2. Create a PostgreSQL database with a hosted provider, such as a Vercel Marketplace PostgreSQL integration, dedicated to this demo.
3. In Vercel, choose **Create New → Project**, and import your new repository.
4. Use the Flask preset (automatic detection), root directory `./` and default command settings. Don't reuse static-only build/install overrides.
5. Before deploying, set the project's environment variables:
   - `DATABASE_URL`: hosted PostgreSQL connection URL
   - `SECRET_KEY`: a private random string of 32+ characters
   - `ADMIN_EMAIL`: your chosen admin email
   - `ADMIN_PASSWORD`: a strong password of 10–128 characters
6. Generate a secret privately with `py -c "import secrets; print(secrets.token_urlsafe(48))"`.
7. Deploy. Visit the site and its `/admin/login` route. Test that data persists after reload/redeployment.

Official documentation: https://vercel.com/docs/frameworks/backend/flask

The complete Flask/SQLite workflow has passed the automated integration test. The live Vercel/hosted PostgreSQL deployment and browser visual rendering have not been verified. This is educational code, not production-ready software. Production would require additional security hardening, rate limits, monitoring, privacy and operational procedures.
