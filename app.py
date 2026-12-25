from flask import Flask, render_template, request, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user 

app = Flask(__name__)
app.config["SECRET_KEY"] = "campusflow-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///campusflow.db"
db = SQLAlchemy(app) 

login_manager = LoginManager()
login_manager.init_app(app)

login_manager.login_view = "login"

class User(db.Model, UserMixin):
    id = db.Column(db.Integer,primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email= db.Column(db.String(200), unique=True, nullable=False)
    password= db.Column(db.String(100), nullable=False)
    role= db. Column(db.String(20), nullable=False)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password,password):
            login_user(user)
            return redirect(url_for("dashboard"))

        else:
            return "Invalid email or password"        

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role")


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

        return redirect(url_for("dashboard"))
    return render_template("register.html")



@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html",name=current_user.name, role=current_user.role)

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return "You have been logged out successfully!"

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)

