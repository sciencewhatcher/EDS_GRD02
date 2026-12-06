from pathlib import Path
from flask import Flask, render_template, redirect, url_for, flash, request, send_file, abort
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import IntegrityError
from config import Config
from models import db, User
from forms import RegistrationForm, LoginForm
from analysis.pipeline import run_pipeline, TABLE_DIR, STATIC_DIR, ANIMATION_DIR

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__)
app.config.from_object(Config)
csrf = CSRFProtect(app)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access the research dashboard."

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.context_processor
def inject_project_info():
    return {"project_title": "Transformer Thermal Anomalies", "topic_id": "GRD-02"}

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "warning")
        else:
            user = User(email=email)
            user.set_password(form.password.data)
            db.session.add(user)
            try:
                db.session.commit()
                flash("Account created. You can now sign in.", "success")
                return redirect(url_for("login"))
            except IntegrityError:
                db.session.rollback()
                flash("That email is already registered.", "warning")
    return render_template("register.html", form=form)

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Welcome back. You are signed in.", "success")
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html", form=form)

@app.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    # GET displays the confirmation page; the actual session change is POST + CSRF protected.
    if request.method == "POST":
        logout_user()
        return render_template("logout.html", logged_out=True)
    return render_template("logout.html", logged_out=False)

@app.route("/dashboard")
@login_required
def dashboard():
    try:
        summary_path = TABLE_DIR / "results.json"
        if not summary_path.exists():
            summary, _ = run_pipeline()
        else:
            import json
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        return render_template("dashboard.html", summary=summary)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        flash(f"Analysis could not be loaded: {exc}", "danger")
        return render_template("dashboard.html", summary=None)

@app.route("/analysis")
@login_required
def analysis_view():
    try:
        import pandas as pd
        csv_path = TABLE_DIR / "cleaned_dataset.csv"
        if not csv_path.exists():
            run_pipeline()
        preview = pd.read_csv(csv_path).head(15).to_dict(orient="records")
        columns = list(preview[0].keys()) if preview else []
        return render_template("analysis.html", preview=preview, columns=columns)
    except (FileNotFoundError, ValueError) as exc:
        flash(f"Dataset analysis error: {exc}", "danger")
        return render_template("analysis.html", preview=[], columns=[])

@app.route("/run-analysis", methods=["POST"])
@login_required
def refresh_analysis():
    try:
        run_pipeline()
        flash("The dataset pipeline ran successfully and outputs were regenerated.", "success")
    except (FileNotFoundError, ValueError, KeyError, OSError) as exc:
        flash(f"Analysis failed: {exc}", "danger")
    return redirect(url_for("dashboard"))

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/outputs/static/<path:filename>")
@login_required
def protected_static_output(filename):
    safe = Path(filename).name
    path = STATIC_DIR / safe
    if not path.exists() or path.parent != STATIC_DIR:
        abort(404)
    return send_file(path)

@app.route("/outputs/animations/<path:filename>")
@login_required
def protected_animation(filename):
    safe = Path(filename).name
    path = ANIMATION_DIR / safe
    if not path.exists() or path.parent != ANIMATION_DIR:
        abort(404)
    return send_file(path)

@app.route("/download/cleaned-data")
@login_required
def download_cleaned():
    path = TABLE_DIR / "cleaned_dataset.csv"
    if not path.exists():
        run_pipeline()
    return send_file(path, as_attachment=True, download_name="cleaned_dataset.csv")

@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404

with app.app_context():
    (BASE_DIR / "instance").mkdir(exist_ok=True)
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
