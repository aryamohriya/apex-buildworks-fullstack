"""Apex Buildworks: a beginner-friendly Flask construction company demo."""
import os
import secrets
from datetime import datetime, timezone, timedelta
from functools import wraps
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv(Path(__file__).with_name(".env"), interpolate=False)
app = Flask(__name__)
hosted = bool(os.getenv("VERCEL"))
database_url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
secret = os.getenv("SECRET_KEY", "")
if len(secret) < 32 or secret.startswith("replace-"):
    raise RuntimeError("Set SECRET_KEY, or run python setup.py first.")
if hosted and not database_url:
    raise RuntimeError("Set DATABASE_URL to a hosted PostgreSQL database on Vercel.")
if database_url and database_url.startswith(("postgres://", "postgresql://")):
    database_url = "postgresql+psycopg://" + database_url.split("://", 1)[1]
app.config.update(
    SECRET_KEY=secret,
    SQLALCHEMY_DATABASE_URI=database_url or "sqlite:///apex.db",
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=hosted,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    MAX_CONTENT_LENGTH=128 * 1024,
)
db = SQLAlchemy(app)

CATEGORIES = ("Residential", "Commercial", "Industrial")
TYPES = ("Residential construction", "Commercial construction", "Industrial construction",
         "Design & project management", "Other")
STATUSES = ("New", "Reviewing", "Proposal ready", "In progress", "Completed", "Closed")
PROJECT_STAGES = ("Concept", "Planning", "Under construction", "Completed")
SERVICES = [
    ("Residential construction", "⌂", "Thoughtfully crafted homes, villas and apartments with attention to materials, finishing and long-term livability.", "Custom homes & villas\nApartment construction\nInterior coordination"),
    ("Commercial construction", "▥", "Functional, modern spaces designed around businesses and the people who use them.", "Office buildings\nRetail and mixed-use spaces\nFit-outs and refurbishments"),
    ("Industrial construction", "▧", "Efficient, robust facilities designed around logistics, workflows and expansion.", "Factories and workshops\nWarehouses\nPre-engineered buildings"),
    ("Design & project management", "◇", "Coordinated support through planning, estimation, scheduling, design development and site execution.", "Project planning & coordination\nBudgeting and estimates\nProgress and quality monitoring"),
]
PROJECTS = [
    ("The Courtyard House", "Residential", "Contemporary residential concept", "A private residence concept focused on natural light, clean concrete lines and a welcoming landscape."),
    ("The Axis Business Centre", "Commercial", "Modern office building concept", "An illustrative office concept with a glazed façade, generous daylight and a flexible floor plan."),
    ("Forge Logistics Hub", "Industrial", "Warehouse and logistics concept", "An industrial facility concept built around efficient movement and adaptable floor space."),
]

# ---------------- Database models ----------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password_hash = db.Column(db.String(300), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="customer")
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    symbol = db.Column(db.String(8), nullable=False, default="◇")
    description = db.Column(db.Text, nullable=False)
    details = db.Column(db.Text, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), unique=True, nullable=False)
    category = db.Column(db.String(30), nullable=False)
    subtitle = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=False)
    stage = db.Column(db.String(30), default="Concept", nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)

class Enquiry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    customer = db.relationship(User)
    project_type = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(160), nullable=False)
    budget = db.Column(db.String(80), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="New", nullable=False)
    reply = db.Column(db.Text, default="", nullable=False)
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

def init_database():
    db.create_all()
    if not Service.query.first():
        for name, symbol, description, details in SERVICES:
            db.session.add(Service(name=name, symbol=symbol, description=description, details=details))
    if not Project.query.first():
        for title, category, subtitle, description in PROJECTS:
            db.session.add(Project(title=title, category=category, subtitle=subtitle, description=description))
    if not User.query.filter_by(role="admin").first():
        email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("ADMIN_PASSWORD", "")
        if not email or "@" not in email or not 10 <= len(password) <= 128 or password.startswith("replace-"):
            raise RuntimeError("Set ADMIN_EMAIL and ADMIN_PASSWORD, or run python setup.py.")
        db.session.add(User(name="Administrator", email=email, password_hash=generate_password_hash(password), role="admin"))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if not User.query.filter_by(role="admin").first():
            raise

initialized = False
init_lock = Lock()

@app.before_request
def prepare_request():
    global initialized
    if not initialized:
        with init_lock:
            if not initialized:
                init_database()
                initialized = True
    if request.method == "POST":
        expected = session.get("csrf_token", "")
        supplied = request.form.get("csrf_token", "")
        if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
            abort(400, "Invalid form token. Refresh the page and try again.")

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]

def current_user():
    return db.session.get(User, session["user_id"]) if session.get("user_id") else None

@app.context_processor
def globals_for_templates():
    return dict(user=current_user(), csrf_token=csrf_token, categories=CATEGORIES,
                statuses=STATUSES, project_stages=PROJECT_STAGES, year=datetime.now().year)

def require_role(role):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                flash("Please sign in to continue.", "info")
                return redirect(url_for("admin_login" if role == "admin" else "login"))
            if user.role != role:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def sign_in(user):
    session.clear()
    session.permanent = True
    session["user_id"] = user.id

def valid_email(email):
    return 3 <= len(email) <= 200 and "@" in email and "." in email.split("@")[-1] and not any(c.isspace() for c in email)

# ---------------- Customer website ----------------
@app.get("/")
def home():
    services = Service.query.filter_by(active=True).order_by(Service.id).all()
    projects = Project.query.filter_by(active=True).order_by(Project.id).all()
    return render_template("home.html", services=services, projects=projects, types=list(dict.fromkeys([s.name for s in services] + ["Other"])))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not (1 <= len(name) <= 80 and valid_email(email)):
            flash("Enter a valid sample name and email.", "error")
        elif not 8 <= len(password) <= 128:
            flash("Use a disposable password of 8–128 characters.", "error")
        elif password != request.form.get("confirm"):
            flash("Passwords do not match.", "error")
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password), role="customer")
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account with this email already exists.", "error")
            else:
                sign_in(user)
                flash("Account created. Welcome to Apex!", "success")
                return redirect(url_for("home") + "#contact")
    return render_template("auth.html", mode="register")

def authenticate(role):
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = User.query.filter_by(email=email, role=role).first()
    if user and len(password) <= 128 and check_password_hash(user.password_hash, password):
        sign_in(user)
        flash("Signed in successfully.", "success")
        return True
    flash("Incorrect email/password or account type.", "error")
    return False

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST" and authenticate("customer"):
        return redirect(url_for("home") + "#contact")
    return render_template("auth.html", mode="login")

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST" and authenticate("admin"):
        return redirect(url_for("admin_dashboard"))
    return render_template("auth.html", mode="admin")

@app.post("/logout")
def logout():
    session.clear()
    flash("You have signed out.", "success")
    return redirect(url_for("home"))

@app.post("/enquiry")
@require_role("customer")
def submit_enquiry():
    ptype = request.form.get("type", "").strip()
    location = request.form.get("location", "").strip()
    budget = request.form.get("budget", "").strip()
    message = request.form.get("message", "").strip()
    types = [s.name for s in Service.query.filter_by(active=True).all()] + ["Other"]
    if ptype not in types or not 1 <= len(location) <= 160 or len(budget) > 80 or not 10 <= len(message) <= 2500:
        flash("Select a valid service, enter a sample city, and provide a brief of 10–2500 characters.", "error")
        return redirect(url_for("home") + "#contact")
    enquiry = Enquiry(user_id=current_user().id, project_type=ptype, location=location, budget=budget, message=message)
    db.session.add(enquiry)
    db.session.commit()
    flash(f"Demo enquiry #{enquiry.id} submitted successfully.", "success")
    return redirect(url_for("my_enquiries"))

@app.get("/my-enquiries")
@require_role("customer")
def my_enquiries():
    enquiries = Enquiry.query.filter_by(user_id=current_user().id).order_by(Enquiry.id.desc()).all()
    return render_template("enquiries.html", enquiries=enquiries)

@app.get("/project/<int:project_id>")
def project_detail(project_id):
    project = db.get_or_404(Project, project_id)
    if not project.active:
        abort(404)
    return render_template("project.html", project=project)

# ---------------- Administrator panel ----------------
@app.get("/admin")
@require_role("admin")
def admin_dashboard():
    enquiries = Enquiry.query.order_by(Enquiry.id.desc()).all()
    return render_template("admin.html", page="dashboard", recent=enquiries[:5],
        total=len(enquiries), new_count=sum(e.status == "New" for e in enquiries),
        customer_count=User.query.filter_by(role="customer").count(),
        project_count=Project.query.filter_by(active=True).count(),
        service_count=Service.query.filter_by(active=True).count())

@app.get("/admin/enquiries")
@require_role("admin")
def admin_enquiries():
    selected = request.args.get("status", "")
    query = Enquiry.query
    if selected in STATUSES:
        query = query.filter_by(status=selected)
    return render_template("admin.html", page="enquiries", enquiries=query.order_by(Enquiry.id.desc()).all(), selected=selected)

@app.route("/admin/enquiries/<int:enquiry_id>", methods=["GET", "POST"])
@require_role("admin")
def admin_enquiry_edit(enquiry_id):
    enquiry = db.get_or_404(Enquiry, enquiry_id)
    if request.method == "POST":
        status = request.form.get("status", "")
        reply = request.form.get("reply", "").strip()
        if status in STATUSES and len(reply) <= 2500:
            enquiry.status, enquiry.reply = status, reply
            db.session.commit()
            flash("Enquiry updated. The customer can see your response.", "success")
            return redirect(url_for("admin_enquiries"))
        flash("Select a valid status and limit the reply to 2500 characters.", "error")
    return render_template("admin.html", page="enquiry_edit", enquiry=enquiry)

@app.get("/admin/projects")
@require_role("admin")
def admin_projects():
    return render_template("admin.html", page="projects", projects=Project.query.order_by(Project.id).all())

@app.route("/admin/projects/new", defaults={"project_id": None}, methods=["GET", "POST"])
@app.route("/admin/projects/<int:project_id>/edit", methods=["GET", "POST"])
@require_role("admin")
def admin_project_edit(project_id):
    project = db.get_or_404(Project, project_id) if project_id else Project(active=True)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "")
        subtitle = request.form.get("subtitle", "").strip()
        description = request.form.get("description", "").strip()
        stage = request.form.get("stage", "")
        if 1 <= len(title) <= 120 and category in CATEGORIES and 1 <= len(subtitle) <= 160 and 1 <= len(description) <= 2500 and stage in PROJECT_STAGES:
            project.title, project.category, project.subtitle = title, category, subtitle
            project.description, project.stage = description, stage
            db.session.add(project)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("A project with this name already exists.", "error")
            else:
                flash("Project saved successfully.", "success")
                return redirect(url_for("admin_projects"))
        else:
            flash("Please fill all fields with valid values.", "error")
    return render_template("admin.html", page="project_edit", project=project, new=project_id is None)

@app.post("/admin/projects/<int:project_id>/toggle")
@require_role("admin")
def admin_project_toggle(project_id):
    project = db.get_or_404(Project, project_id)
    project.active = not project.active
    db.session.commit()
    flash("Project visibility updated.", "success")
    return redirect(url_for("admin_projects"))

@app.get("/admin/services")
@require_role("admin")
def admin_services():
    return render_template("admin.html", page="services", services=Service.query.order_by(Service.id).all())

@app.route("/admin/services/new", defaults={"service_id": None}, methods=["GET", "POST"])
@app.route("/admin/services/<int:service_id>/edit", methods=["GET", "POST"])
@require_role("admin")
def admin_service_edit(service_id):
    service = db.get_or_404(Service, service_id) if service_id else Service(active=True, symbol="◇")
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        details = request.form.get("details", "").strip()
        if 1 <= len(name) <= 120 and 1 <= len(description) <= 2500 and 1 <= len(details) <= 1500:
            service.name, service.description, service.details = name, description, details
            db.session.add(service)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("A service with this name already exists.", "error")
            else:
                flash("Service saved successfully.", "success")
                return redirect(url_for("admin_services"))
        else:
            flash("Please fill all fields with valid values.", "error")
    return render_template("admin.html", page="service_edit", service=service, new=service_id is None)

@app.post("/admin/services/<int:service_id>/toggle")
@require_role("admin")
def admin_service_toggle(service_id):
    service = db.get_or_404(Service, service_id)
    service.active = not service.active
    db.session.commit()
    flash("Service visibility updated.", "success")
    return redirect(url_for("admin_services"))

@app.get("/admin/customers")
@require_role("admin")
def admin_customers():
    return render_template("admin.html", page="customers", customers=User.query.filter_by(role="customer").order_by(User.id.desc()).all())

@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
def error_page(error):
    return render_template("error.html", error=error), error.code

if __name__ == "__main__":
    with app.app_context():
        init_database()
        initialized = True
    app.run(host="127.0.0.1", port=5000, debug=False)
