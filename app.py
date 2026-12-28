
import os
import uuid

from datetime import datetime

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, abort
)

from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from flask_sqlalchemy import SQLAlchemy

from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)

app = Flask(__name__)

app.config["SECRET_KEY"] = "campusflow-secret-key-change-before-deployment"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///campusflow_test.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

db = SQLAlchemy(app)

# ---------------- ACADEMIC CALENDAR UPLOAD SETTINGS ----------------

CALENDAR_UPLOAD_FOLDER = os.path.join(
    app.root_path, "static", "uploads", "academic_calendar"
)

os.makedirs(CALENDAR_UPLOAD_FOLDER, exist_ok=True)

ALLOWED_CALENDAR_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


# ---------------- HOME PAGE PLACEMENT IMAGE SETTINGS ----------------

PLACEMENT_UPLOAD_FOLDER = os.path.join(
    app.root_path, "static", "uploads", "placement_images"
)

os.makedirs(PLACEMENT_UPLOAD_FOLDER, exist_ok=True)

ALLOWED_PLACEMENT_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


# ---------------- ACHIEVEMENT UPLOAD SETTINGS ----------------

ACHIEVEMENT_UPLOAD_FOLDER = os.path.join(
    app.root_path, "static", "uploads", "achievements"
)

os.makedirs(ACHIEVEMENT_UPLOAD_FOLDER, exist_ok=True)

ALLOWED_ACHIEVEMENT_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

# ---------------- UPLOAD HOME PAGE PLACEMENT IMAGE ----------------

@app.route("/upload-placement-image", methods=["POST"])
@login_required
def upload_placement_image():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    if "placement_image" not in request.files:
        flash("Please select an image.", "danger")
        return redirect(url_for("faculty_dashboard"))

    file = request.files["placement_image"]

    if file.filename == "":
        flash("No image selected.", "danger")
        return redirect(url_for("faculty_dashboard"))

    filename = secure_filename(file.filename)

    extension = (
        filename.rsplit(".", 1)[-1].lower()
        if "." in filename else ""
    )

    if extension not in ALLOWED_PLACEMENT_EXTENSIONS:
        flash("Only PNG, JPG, JPEG and WEBP images are allowed.", "danger")
        return redirect(url_for("faculty_dashboard"))

    unique_filename = f"{uuid.uuid4().hex}.{extension}"

    file.save(
        os.path.join(PLACEMENT_UPLOAD_FOLDER, unique_filename)
    )

    new_image = HomePagePlacementImage(
        image_name=unique_filename,
        uploaded_by=current_user.id
    )

    db.session.add(new_image)
    db.session.commit()

    flash("Student placement image uploaded successfully!", "success")

    return redirect(url_for("faculty_dashboard"))

# ---------------- MANAGE PLACEMENT IMAGES ----------------

@app.route("/manage-placement-images")
@login_required
def manage_placement_images():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    images = HomePagePlacementImage.query.filter_by(
        uploaded_by=current_user.id
    ).order_by(
        HomePagePlacementImage.upload_date.desc()
    ).all()

    return render_template(
        "manage_placement_images.html",
        images=images
    )


# ---------------- DELETE PLACEMENT IMAGE ----------------

@app.route("/delete-placement-image/<int:image_id>", methods=["POST"])
@login_required
def delete_placement_image(image_id):

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    image = HomePagePlacementImage.query.filter_by(
        id=image_id,
        uploaded_by=current_user.id
    ).first_or_404()

    image_path = os.path.join(
        PLACEMENT_UPLOAD_FOLDER,
        image.image_name
    )

    if os.path.exists(image_path):
        os.remove(image_path)

    db.session.delete(image)
    db.session.commit()

    flash("Placement image deleted successfully!", "success")

    return redirect(url_for("manage_placement_images"))

# ---------------- LOGIN MANAGER ----------------

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please login to access this page."
login_manager.login_message_category = "warning"

# ---------------- USER MODEL ----------------

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)

    login_id = db.Column(db.String(50), unique=True, nullable=True)

    password = db.Column(db.String(255), nullable=False)

    role = db.Column(db.String(20), nullable=False)

    child_prn = db.Column(db.String(30), nullable=True)

    projects = db.relationship("Project", back_populates="owner")

    project_requests = db.relationship(
        "ProjectRequest",
        foreign_keys="ProjectRequest.requester_id",
        back_populates="requester"
    )

# ---------------- PROJECT MODEL ----------------

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    required_skills = db.Column(db.String(300), nullable=False)

    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    owner = db.relationship("User", back_populates="projects")

    requests = db.relationship(
        "ProjectRequest",
        back_populates="project",
        cascade="all, delete-orphan"
    )


# ---------------- FACULTY COURSE MODEL ----------------

class FacultyCourse(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)

    message = db.Column(db.Text, nullable=False)

    resource_links = db.Column(db.Text, nullable=True)

    faculty_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    upload_date = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    faculty = db.relationship("User")


# ---------------- ASSIGNMENT MODEL ----------------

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


# ---------------- PROJECT REQUEST MODEL ----------------

class ProjectRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    project_id = db.Column(
        db.Integer,
        db.ForeignKey("project.id"),
        nullable=False
    )

    requester_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    student_message = db.Column(
        db.Text,
        nullable=False,
        default=""
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="Pending"
    )

    response_message = db.Column(
        db.Text,
        nullable=True
    )

    leader_phone = db.Column(
        db.String(20),
        nullable=True
    )

    project = db.relationship(
        "Project",
        back_populates="requests"
    )

    requester = db.relationship(
        "User",
        foreign_keys=[requester_id],
        back_populates="project_requests"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "project_id",
            "requester_id",
            name="unique_project_request"
        ),
    )



# ---------------- ACADEMIC CALENDAR MODEL ----------------

class AcademicCalendar(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    image_name = db.Column(db.String(255), nullable=False)

    uploaded_by = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    upload_date = db.Column(
        db.DateTime,
        nullable=False,
        default=db.func.current_timestamp()
    )

    faculty = db.relationship("User")

# ---------------- HOME PAGE PLACEMENT IMAGES MODEL ----------------

class HomePagePlacementImage(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    image_name = db.Column(db.String(255), nullable=False)

    uploaded_by = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    upload_date = db.Column(
        db.DateTime,
        nullable=False,
        default=db.func.current_timestamp()
    )

    faculty = db.relationship("User")

# ---------------- FACULTY GALLERY MODEL ----------------

class GalleryImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    image_name = db.Column(db.String(255), nullable=False)

    uploaded_by = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    upload_date = db.Column(
        db.DateTime,
        nullable=False,
        default=db.func.current_timestamp()
    )

    faculty = db.relationship("User")

# ---------------- ACHIEVEMENT MODEL ----------------

class Achievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image_name = db.Column(db.String(255))

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    upload_date = db.Column(
        db.DateTime,
        nullable=False,
        default=db.func.current_timestamp()
    )

    user = db.relationship("User")

    reactions = db.relationship(
        "AchievementReaction",
        back_populates="achievement",
        cascade="all, delete-orphan"
    )


# ---------------- ACHIEVEMENT REACTION MODEL ----------------

class AchievementReaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    achievement_id = db.Column(
        db.Integer,
        db.ForeignKey("achievement.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    achievement = db.relationship(
        "Achievement",
        back_populates="reactions"
    )

    user = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint(
            "achievement_id",
            "user_id",
            name="unique_achievement_reaction"
        ),
    )
# ---------------- ACADEMIC RECORD MODEL ----------------

class AcademicRecord(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    semester = db.Column(
        db.Integer,
        nullable=False
    )

    pointer = db.Column(
        db.Float,
        nullable=False
    )

    semester_credits = db.Column(
        db.Float,
        nullable=True
    )

    student = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "semester",
            name="unique_student_semester_record"
        ),
    )


# ---------------- BACKLOG SUBJECT MODEL ----------------

class BacklogSubject(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    semester = db.Column(
        db.Integer,
        nullable=False
    )

    subject_name = db.Column(
        db.String(150),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False
    )

    student = db.relationship("User")

# ---------------- USER LOADER ----------------

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------- HOME PAGE ----------------

@app.route("/")
def home():

    placement_images = HomePagePlacementImage.query.order_by(
        HomePagePlacementImage.upload_date.desc()
    ).all()

    return render_template(
        "index.html",
        placement_images=placement_images
    )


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

        login_id = (request.form.get("login_id") or "").strip()
        password = request.form.get("password") or ""
        selected_role = (request.form.get("role") or "").strip().lower()

        if not login_id or not password or not selected_role:
            flash("Please fill in all login fields.", "danger")
            return redirect(url_for("login"))

        if selected_role not in ["student", "faculty", "hod", "parent", "superadmin"]:
            flash("Please select a valid account type.", "danger")
            return redirect(url_for("login"))

        user = User.query.filter_by(login_id=login_id).first()

        if not user or not check_password_hash(user.password, password):
            flash("Invalid login ID or password.", "danger")
            return redirect(url_for("login"))

        if (user.role or "").strip().lower() != selected_role:
            flash("Selected account type does not match your account.", "danger")
            return redirect(url_for("login"))

        login_user(user)
        flash(f"Welcome back, {user.name}!", "success")

        return redirect(url_for("dashboard"))

    return render_template("login.html")


# ---------------- REGISTRATION SYSTEM ----------------


@app.route("/register", methods=["GET", "POST"])
@login_required
def register():

    # Only Admin can access registration
    if current_user.role.strip().lower() != "superadmin":
        abort(403)

    if request.method == "POST":

        name = (request.form.get("name") or "").strip()
        prn = (request.form.get("prn") or "").strip()
        password = request.form.get("password") or ""
        role = (request.form.get("role") or "student").strip().lower()

        if not name or not prn or not password:
            flash("Please fill in all registration fields.", "danger")
            return redirect(url_for("register"))

        if role != "student":
            flash("Only student registration is available currently.", "danger")
            return redirect(url_for("register"))

        if len(password) < 7:
            flash("Password must contain at least 7 characters.", "danger")
            return redirect(url_for("register"))

        existing_user = User.query.filter_by(login_id=prn).first()

        if existing_user:
            flash("This PRN is already registered.", "danger")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        new_user = User(
            name=name,
            login_id=prn,
            password=hashed_password,
            role="student"
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Student account created successfully!", "success")

        return redirect(url_for("register"))

    return render_template("register.html")


# ---------------- ADMIN: REGISTER FACULTY ----------------

@app.route("/register-faculty", methods=["GET", "POST"])
@login_required
def register_faculty():

    # Only Admin can register faculty
    if current_user.role.strip().lower() != "superadmin":
        abort(403)

    if request.method == "POST":

        name = (request.form.get("name") or "").strip()
        teacher_id = (request.form.get("teacher_id") or "").strip()
        password = request.form.get("password") or ""

        if not name or not teacher_id or not password:
            flash("Please fill in all fields.", "danger")
            return redirect(url_for("register_faculty"))

        if len(password) < 7:
            flash("Password must contain at least 7 characters.", "danger")
            return redirect(url_for("register_faculty"))

        # Check faculty account limit
        faculty_count = User.query.filter_by(role="faculty").count()

        if faculty_count >= 22:
            flash("Maximum limit of 22 faculty accounts reached.", "danger")
            return redirect(url_for("register_faculty"))

        # Check duplicate Teacher ID
        existing_user = User.query.filter_by(login_id=teacher_id).first()

        if existing_user:
            flash("This Teacher ID is already registered.", "danger")
            return redirect(url_for("register_faculty"))

        new_faculty = User(
            name=name,
            login_id=teacher_id,
            password=generate_password_hash(password),
            role="faculty"
        )

        db.session.add(new_faculty)
        db.session.commit()

        flash("Faculty account created successfully!", "success")
        return redirect(url_for("register_faculty"))

    faculty_count = User.query.filter_by(role="faculty").count()

    return render_template(
        "register_faculty.html",
        faculty_count=faculty_count
    )

# ---------------- DASHBOARD ROUTING ----------------

@app.route("/dashboard")
@login_required
def dashboard():

    role = current_user.role.strip().lower()

    if role == "student":
        return redirect(url_for("student_dashboard"))

    elif role == "faculty":
        return redirect(url_for("faculty_dashboard"))

    elif role == "hod":
        return redirect(url_for("hod_dashboard"))

    elif role == "parent":
        return redirect(url_for("parent_dashboard"))

    elif role == "superadmin":
        return redirect(url_for("superadmin_dashboard"))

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


# ---------------- HOD DASHBOARD ----------------

@app.route("/hod/dashboard")
@login_required
def hod_dashboard():

    if current_user.role.strip().lower() != "hod":
        abort(403)

    return render_template(
        "dashboard.html",
        name=current_user.name,
        role="HOD",
        dashboard_type="hod"
    )


# ---------------- PARENT DASHBOARD ----------------

@app.route("/parent/dashboard")
@login_required
def parent_dashboard():

    if current_user.role.strip().lower() != "parent":
        abort(403)

    return render_template(
        "dashboard.html",
        name=current_user.name,
        role="Parent",
        dashboard_type="parent"
    )
# ---------------- SUPER ADMIN DASHBOARD ----------------

@app.route("/superadmin/dashboard")
@login_required
def superadmin_dashboard():

    if current_user.role.strip().lower() != "superadmin":
        abort(403)

    return render_template(
        "superadmin_dashboard.html",
        name=current_user.name
    )

# ---------------- PROJECTS PAGE ----------------

@app.route("/projects")
@login_required
def projects():

    all_projects = Project.query.order_by(
        Project.id.desc()
    ).all()

    return render_template(
        "projects.html",
        projects=all_projects
    )


# ---------------- FACULTY COURSES PAGE ----------------

@app.route("/courses")
@login_required
def courses():

    role = current_user.role.strip().lower()

    if role not in ["faculty", "student"]:
        abort(403)

    all_courses = FacultyCourse.query.order_by(
        FacultyCourse.upload_date.desc()
    ).all()

    return render_template(
        "courses.html",
        courses=all_courses
    )


# ---------------- ADD FACULTY COURSE ----------------

@app.route("/add-course", methods=["POST"])
@login_required
def add_course():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    title = (request.form.get("title") or "").strip()
    message = (request.form.get("message") or "").strip()
    links_text = (request.form.get("resource_links") or "").strip()

    if not title or not message:
        flash("Please enter the course title and message.", "danger")
        return redirect(url_for("courses"))

    # Accept one URL per line.
    links = [
        line.strip()
        for line in links_text.splitlines()
        if line.strip()
    ]

    # Only allow HTTP and HTTPS links.
    for link in links:
        if not link.startswith(("https://", "http://")):
            flash("All resource links must start with http:// or https://.", "danger")
            return redirect(url_for("courses"))

    new_course = FacultyCourse(
        title=title,
        message=message,
        resource_links="\n".join(links),
        faculty_id=current_user.id
    )

    db.session.add(new_course)
    db.session.commit()

    flash("Course published successfully!", "success")

    return redirect(url_for("courses"))


# ---------------- DELETE FACULTY COURSE ----------------

@app.route("/delete-course/<int:course_id>", methods=["POST"])
@login_required
def delete_course(course_id):

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    course = db.session.get(FacultyCourse, course_id)

    if not course:
        abort(404)

    # Faculty can delete only their own courses.
    if course.faculty_id != current_user.id:
        abort(403)

    db.session.delete(course)
    db.session.commit()

    flash("Course deleted successfully!", "success")

    return redirect(url_for("courses"))



# ---------------- ASSIGNMENTS PAGE ----------------

@app.route("/assignments")
@login_required
def assignments():

    role = current_user.role.strip().lower()

    if role == "faculty":

        all_assignments = Assignment.query.filter_by(
            faculty_id=current_user.id
        ).order_by(Assignment.due_date.asc()).all()

    elif role == "student":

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

    assignment = db.session.get(Assignment, assignment_id)

    if not assignment:
        abort(404)

    if assignment.faculty_id != current_user.id:
        abort(403)

    db.session.delete(assignment)
    db.session.commit()

    flash("Assignment deleted successfully!", "success")

    return redirect(url_for("assignments"))


# ---------------- ADD PROJECT ----------------

@app.route("/add-project", methods=["GET", "POST"])
@login_required
def add_project():

    if current_user.role.strip().lower() != "student":
        abort(403)

    if request.method == "POST":

        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        required_skills = (request.form.get("required_skills") or "").strip()

        if not title or not description or not required_skills:
            flash("Please fill in all project details.", "danger")
            return redirect(url_for("add_project"))

        new_project = Project(
            title=title,
            description=description,
            required_skills=required_skills,
            owner_id=current_user.id
        )

        db.session.add(new_project)
        db.session.commit()

        flash("Project published successfully!", "success")

        return redirect(url_for("projects"))

    return render_template("add_project.html")




# ---------------- REQUEST TO JOIN PROJECT ----------------

@app.route("/request-project/<int:project_id>", methods=["POST"])
@login_required
def request_project(project_id):

    if current_user.role.strip().lower() != "student":
        abort(403)

    project = db.session.get(Project, project_id)

    if not project:
        abort(404)

    if project.owner_id == current_user.id:
        flash("You cannot request to join your own project.", "warning")
        return redirect(url_for("projects"))

    student_message = (
        request.form.get("student_message") or ""
    ).strip()

    if not student_message:
        flash(
            "Please describe your skills and experience before requesting.",
            "danger"
        )
        return redirect(url_for("projects"))

    existing_request = ProjectRequest.query.filter_by(
        project_id=project_id,
        requester_id=current_user.id
    ).first()

    if existing_request:
        flash(
            "You have already requested to join this project.",
            "warning"
        )
        return redirect(url_for("projects"))

    new_request = ProjectRequest(
        project_id=project_id,
        requester_id=current_user.id,
        student_message=student_message,
        status="Pending"
    )

    db.session.add(new_request)
    db.session.commit()

    flash("Your project request has been sent successfully!", "success")

    return redirect(url_for("projects"))

# ---------------- MY PROJECT REQUESTS ----------------

@app.route("/my-requests")
@login_required
def my_requests():

    if current_user.role.strip().lower() != "student":
        abort(403)

    my_requests_list = (
        ProjectRequest.query
        .filter_by(requester_id=current_user.id)
        .order_by(ProjectRequest.id.desc())
        .all()
    )

    return render_template(
        "my_requests.html",
        requests=my_requests_list
    )


# ---------------- APPLICATIONS FOR MY PROJECTS ----------------

@app.route("/my-project-requests")
@login_required
def my_project_requests():

    if current_user.role.strip().lower() != "student":
        abort(403)

    requests = (
        ProjectRequest.query
        .join(Project)
        .filter(Project.owner_id == current_user.id)
        .order_by(ProjectRequest.id.desc())
        .all()
    )

    return render_template(
        "my_project_requests.html",
        requests=requests
    )

# ---------------- ACCEPT / REJECT PROJECT REQUEST ----------------

@app.route(
    "/update-project-request/<int:request_id>/<action>",
    methods=["POST"]
)
@login_required
def update_project_request(request_id, action):

    if current_user.role.strip().lower() != "student":
        abort(403)

    project_request = db.session.get(ProjectRequest, request_id)

    if not project_request:
        abort(404)

    # Only the project uploader can process this request.
    if project_request.project.owner_id != current_user.id:
        abort(403)

    if action not in ["accept", "reject"]:
        abort(400)

    if project_request.status != "Pending":
        flash("This request has already been processed.", "info")
        return redirect(url_for("my_project_requests"))

    response_message = (
        request.form.get("response_message") or ""
    ).strip()

    leader_phone = (
        request.form.get("leader_phone") or ""
    ).strip()

    if not response_message:
        flash(
            "Please enter a message for the student.",
            "danger"
        )
        return redirect(url_for("my_project_requests"))

    if action == "accept":

        # Check that a valid contact number has been provided.
        phone_digits = "".join(
            character for character in leader_phone
            if character.isdigit()
        )

        if not leader_phone or not (7 <= len(phone_digits) <= 15):
            flash(
                "A valid project leader phone number is compulsory for acceptance.",
                "danger"
            )
            return redirect(url_for("my_project_requests"))

        project_request.status = "Accepted"
        project_request.response_message = response_message
        project_request.leader_phone = leader_phone

        flash("Student request accepted successfully!", "success")

    else:

        project_request.status = "Rejected"
        project_request.response_message = response_message

        # Do not retain a phone number for rejected requests.
        project_request.leader_phone = None

        flash("Student request rejected.", "warning")

    db.session.commit()

    return redirect(url_for("my_project_requests"))
# ---------------- FACULTY UPLOAD ACADEMIC DATA ----------------

@app.route("/upload-academic-data", methods=["GET", "POST"])
@login_required
def upload_academic_data():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    return render_template("upload_academic_data.html")
# ---------------- ACADEMIC GROWTH ----------------

@app.route("/academic-growth")
@login_required
def academic_growth():

    role = current_user.role.strip().lower()

    if role == "student":

        student_id = current_user.id
        student_name = current_user.name

    elif role == "parent":

        if not current_user.child_prn:
            abort(403)

        child = User.query.filter_by(
            login_id=current_user.child_prn,
            role="student"
        ).first()

        if not child:
            abort(404)

        student_id = child.id
        student_name = child.name

    else:
        abort(403)

    records = AcademicRecord.query.filter_by(
        student_id=student_id
    ).order_by(AcademicRecord.semester).all()

    backlogs = BacklogSubject.query.filter_by(
        student_id=student_id
    ).order_by(BacklogSubject.semester).all()

    return render_template(
        "academic_growth.html",
        records=records,
        backlogs=backlogs,
        name=student_name
    )
# ---------------- ANNUAL ACADEMIC CALENDAR ----------------

@app.route("/academic-calendar")
@login_required
def academic_calendar():

    role = current_user.role.strip().lower()

    if role not in ["student", "faculty"]:
        abort(403)

    images = AcademicCalendar.query.order_by(
        AcademicCalendar.upload_date.desc()
    ).all()

    return render_template(
        "academic_calendar.html",
        images=images
    )


# ---------------- UPLOAD CALENDAR IMAGE ----------------

@app.route("/upload-calendar", methods=["POST"])
@login_required
def upload_calendar():

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    if "calendar_image" not in request.files:
        flash("Please select an image.", "danger")
        return redirect(url_for("academic_calendar"))

    file = request.files["calendar_image"]

    if file.filename == "":
        flash("No image selected.", "danger")
        return redirect(url_for("academic_calendar"))

    filename = secure_filename(file.filename)

    extension = (
        filename.rsplit(".", 1)[-1].lower()
        if "." in filename else ""
    )

    if extension not in ALLOWED_CALENDAR_EXTENSIONS:
        flash(
            "Only PNG, JPG, JPEG and WEBP images are allowed.",
            "danger"
        )
        return redirect(url_for("academic_calendar"))

    unique_filename = f"{uuid.uuid4().hex}.{extension}"

    file.save(
        os.path.join(CALENDAR_UPLOAD_FOLDER, unique_filename)
    )

    new_image = AcademicCalendar(
        image_name=unique_filename,
        uploaded_by=current_user.id
    )

    db.session.add(new_image)
    db.session.commit()

    flash("Calendar image uploaded successfully!", "success")

    return redirect(url_for("academic_calendar"))


# ---------------- DELETE CALENDAR IMAGE ----------------

@app.route("/delete-calendar/<int:image_id>", methods=["POST"])
@login_required
def delete_calendar(image_id):

    if current_user.role.strip().lower() != "faculty":
        abort(403)

    image = db.session.get(AcademicCalendar, image_id)

    if not image:
        abort(404)

    image_path = os.path.join(
        CALENDAR_UPLOAD_FOLDER,
        image.image_name
    )

    db.session.delete(image)
    db.session.commit()

    if os.path.exists(image_path):
        os.remove(image_path)

    flash("Calendar image deleted successfully!", "success")

    return redirect(url_for("academic_calendar"))


# ---------------- STUDENT MILESTONE PAGE ----------------

@app.route("/milestones")
@login_required
def milestones():

    achievements = Achievement.query.order_by(
        Achievement.upload_date.desc()
    ).all()

    return render_template(
        "milestones.html",
        achievements=achievements
    )

# ---------------- ADD ACHIEVEMENT PAGE ----------------

@app.route("/add-achievement")
@login_required
def add_achievement():

    role = current_user.role.strip().lower()

    if role not in ["student", "faculty", "hod"]:
        abort(403)

    return render_template("add_achievement.html")

# ---------------- UPLOAD ACHIEVEMENT ----------------

@app.route("/upload-achievement", methods=["POST"])
@login_required
def upload_achievement():

    role = current_user.role.strip().lower()

    if role not in ["student", "faculty", "hod"]:
        abort(403)

    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()

    if not title or not description:
        flash("Please enter the title and description.", "danger")
        return redirect(url_for("milestones"))

    image = request.files.get("image")
    image_name = None

    if image and image.filename:

        filename = secure_filename(image.filename)

        extension = (
            filename.rsplit(".", 1)[-1].lower()
            if "." in filename else ""
        )

        if extension not in ALLOWED_ACHIEVEMENT_EXTENSIONS:
            flash(
                "Only PNG, JPG, JPEG and WEBP images are allowed.",
                "danger"
            )
            return redirect(url_for("milestones"))

        image_name = f"{uuid.uuid4().hex}.{extension}"

        image.save(
            os.path.join(ACHIEVEMENT_UPLOAD_FOLDER, image_name)
        )

    achievement = Achievement(
        title=title,
        description=description,
        image_name=image_name,
        user_id=current_user.id
    )

    db.session.add(achievement)
    db.session.commit()

    flash("Achievement uploaded successfully!", "success")

    return redirect(url_for("milestones"))


# ---------------- GIVE OR REMOVE THUMBS UP ----------------

@app.route("/react-achievement/<int:achievement_id>", methods=["POST"])
@login_required
def react_achievement(achievement_id):

    achievement = db.session.get(Achievement, achievement_id)

    if not achievement:
        abort(404)

    existing_reaction = AchievementReaction.query.filter_by(
        achievement_id=achievement_id,
        user_id=current_user.id
    ).first()

    if existing_reaction:
        db.session.delete(existing_reaction)
        flash("Your reaction has been removed.", "info")

    else:
        reaction = AchievementReaction(
            achievement_id=achievement_id,
            user_id=current_user.id
        )

        db.session.add(reaction)
        flash("You gave a thumbs up!", "success")

    db.session.commit()

    return redirect(url_for("milestones"))


# ---------------- DELETE OWN ACHIEVEMENT ----------------

@app.route("/delete-achievement/<int:achievement_id>", methods=["POST"])
@login_required
def delete_achievement(achievement_id):

    achievement = db.session.get(Achievement, achievement_id)

    if not achievement:
        abort(404)

    if achievement.user_id != current_user.id:
        abort(403)

    if achievement.image_name:

        image_path = os.path.join(
            ACHIEVEMENT_UPLOAD_FOLDER,
            achievement.image_name
        )

        if os.path.exists(image_path):
            os.remove(image_path)

    db.session.delete(achievement)
    db.session.commit()

    flash("Achievement deleted successfully!", "success")

    return redirect(url_for("milestones"))


# ---------------- LOGOUT ----------------

@app.route("/logout", methods=["GET", "POST"])
@login_required
def logout():

    logout_user()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("login"))

# ---------------- CHANGE PASSWORD ----------------

@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():

    if request.method == "POST":

        current_password = request.form.get("current_password")
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")

        if not check_password_hash(current_user.password, current_password):
            flash("Current password is incorrect.", "danger")
            return redirect(url_for("change_password"))

        if new_password != confirm_password:
            flash("New passwords do not match.", "danger")
            return redirect(url_for("change_password"))

        if len(new_password) < 7:
            flash("Password must contain at least 7 characters.", "danger")
            return redirect(url_for("change_password"))

        current_user.password = generate_password_hash(new_password)
        db.session.commit()

        flash("Password changed successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("change_password.html")

# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":

    from sqlalchemy import inspect, text

    with app.app_context():

        db.create_all()

        inspector = inspect(db.engine)

        existing_columns = {
            column["name"]
            for column in inspector.get_columns("project_request")
        }

        with db.engine.begin() as connection:

            if "student_message" not in existing_columns:
                connection.execute(text(
                    "ALTER TABLE project_request "
                    "ADD COLUMN student_message TEXT NOT NULL DEFAULT ''"
                ))

            if "response_message" not in existing_columns:
                connection.execute(text(
                    "ALTER TABLE project_request "
                    "ADD COLUMN response_message TEXT"
                ))

            if "leader_phone" not in existing_columns:
                connection.execute(text(
                    "ALTER TABLE project_request "
                    "ADD COLUMN leader_phone VARCHAR(20)"
                ))

        print("Database updated successfully!")

    app.run(debug=True)
