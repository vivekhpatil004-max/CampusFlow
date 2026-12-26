import os

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "campusflow-secret-key-change-before-deployment"
)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///campusflow.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please login to access this page."
login_manager.login_message_category = "warning"


# ---------------- USER MODEL ----------------

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False)

    projects = db.relationship("Project", back_populates="owner")


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    required_skills = db.Column(db.String(300), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    owner = db.relationship("User", back_populates="projects")

class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    faculty_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )
# ---------------- USER LOADER ----------------

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------- HOME PAGE ----------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------- ABOUT PAGE ----------------

@app.route("/about")
def about():
    return render_template("about.html")


# ---------------- LOGIN SYSTEM ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        selected_role = (request.form.get("role") or "").strip().lower()

        if not email or not password or not selected_role:
            flash("Please fill in all login fields.", "danger")
            return redirect(url_for("login"))

        if selected_role not in ["student", "faculty"]:
            flash("Please select a valid account type.", "danger")
            return redirect(url_for("login"))

        user = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password, password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))

        if (user.role or "").strip().lower() != selected_role:
            flash("Selected account type does not match your registered role.", "danger")
            return redirect(url_for("login"))

        login_user(user)

        flash(f"Welcome back, {user.name}!", "success")

        return redirect(url_for("dashboard"))

    return render_template("login.html")


# ---------------- REGISTRATION SYSTEM ----------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        role = (request.form.get("role") or "").strip()

        if not name or not email or not password or not role:
            flash("Please fill in all registration fields.", "danger")
            return redirect(url_for("register"))

        if role.lower() not in ["student", "faculty"]:
            flash("Please select a valid account type.", "danger")
            return redirect(url_for("register"))

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("An account with this email already exists.", "danger")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        new_user = User(
            name=name,
            email=email,
            password=hashed_password,
            role=role
        )

        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)

        flash("Registration successful!", "success")

        return redirect(url_for("dashboard"))

    return render_template("register.html")




# ---------------- DASHBOARD ROUTING ----------------

@app.route("/dashboard")
@login_required
def dashboard():

    role = current_user.role.strip().lower()

    if role == "student":
        return redirect(url_for("student_dashboard"))

    elif role == "faculty":
        return redirect(url_for("faculty_dashboard"))

    abort(403)


# ---------------- STUDENT DASHBOARD ----------------

@app.route("/student/dashboard")
@login_required
def student_dashboard():

    if current_user.role.strip().lower() != "student":
        abort(403)

    return render_template(
        "dashboard.html",
        name=current_user.name,
        role="Student",
        dashboard_type="student"
    )


# ---------------- FACULTY DASHBOARD ----------------

@app.route("/faculty/dashboard")
@login_required
def faculty_dashboard():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    return render_template(
        "dashboard.html",
        name=current_user.name,
        role="Faculty",
        dashboard_type="faculty"
    )

# ---------------- PROJECTS PAGE ----------------

@app.route("/projects")
@login_required
def projects():
    all_projects = Project.query.order_by(Project.id.desc()).all()

    return render_template(
        "projects.html",
        projects=all_projects
    )
# ---------------- ASSIGNMENTS PAGE ----------------

@app.route("/assignments")
@login_required
def assignments():

    if current_user.role.strip().lower() == "faculty":

        # Faculty can see only their own assignments
        all_assignments = Assignment.query.filter_by(
            faculty_id=current_user.id
        ).order_by(Assignment.due_date.asc()).all()

    elif current_user.role.strip().lower() == "student":

        # Students can see all published assignments
        all_assignments = Assignment.query.order_by(
            Assignment.due_date.asc()
        ).all()

    else:
        abort(403)

    return render_template(
        "assignments.html",
        assignments=all_assignments
    )

# ---------------- ADD ASSIGNMENT ----------------

@app.route("/add_assignment", methods=["GET", "POST"])
@login_required
def add_assignment():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    if request.method == "POST":

        title = request.form.get("title")
        description = request.form.get("description")
        subject = request.form.get("subject")
        due_date = request.form.get("due_date")

        from datetime import datetime

        new_assignment = Assignment(
            title=title,
            description=description,
            subject=subject,
            due_date=datetime.strptime(
                due_date, "%Y-%m-%d"
            ).date(),
            faculty_id=current_user.id
        )

        db.session.add(new_assignment)
        db.session.commit()

        flash("Assignment added successfully!", "success")

        return redirect(url_for("assignments"))

    return render_template("add_assignment.html")


# ---------------- DELETE ASSIGNMENT ----------------

@app.route("/delete_assignment/<int:assignment_id>", methods=["POST"])
@login_required
def delete_assignment(assignment_id):

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    assignment = Assignment.query.get_or_404(assignment_id)

    # Faculty can delete only their own assignments
    if assignment.faculty_id != current_user.id:
        abort(403)

    db.session.delete(assignment)
    db.session.commit()

    flash("Assignment deleted successfully!", "success")

    return redirect(url_for("assignments"))
 
# ---------------- LOGOUT ----------------

@app.route("/logout", methods=["GET", "POST"])
@login_required
def logout():

    logout_user()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("login"))


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(debug=True)
