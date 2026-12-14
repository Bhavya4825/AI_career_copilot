import json
import os

from dotenv import load_dotenv
load_dotenv()

import PyPDF2
import docx
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash

from db import Base, engine, SessionLocal
import models
from ai import analyze_resume

app = Flask(__name__)   # automatically uses the static/ and templates/ folders
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

Base.metadata.create_all(bind=engine)


# ---------- helpers ----------
def extract_text(file):
    """Return plain text from an uploaded .pdf or .docx file."""
    name = file.filename.lower()

    if name.endswith(".pdf"):
        reader = PyPDF2.PdfReader(file)
        return "\n".join((page.extract_text() or "") for page in reader.pages)

    if name.endswith(".docx"):
        document = docx.Document(file)
        return "\n".join(p.text for p in document.paragraphs)

    raise ValueError("Only .pdf and .docx files are supported")


# ---------- home ----------
@app.route("/")
def home():
    if "user" in session:
        return redirect("/dashboard")
    return redirect("/login")


# ---------- signup ----------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    db = SessionLocal()
    try:
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if len(password) < 6:
                return "Password must be at least 6 characters"

            if db.query(models.User).filter_by(email=email).first():
                return "User already exists"

            user = models.User(email=email, password=generate_password_hash(password))
            db.add(user)
            db.commit()
            return redirect("/login")

        return render_template("signup.html")
    finally:
        db.close()


# ---------- login ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    db = SessionLocal()
    try:
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            user = db.query(models.User).filter_by(email=email).first()

            if user and check_password_hash(user.password, password):
                session["user"] = user.email
                return redirect("/dashboard")
            return "Invalid credentials"

        return render_template("login.html")
    finally:
        db.close()


# ---------- dashboard ----------
@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if "user" not in session:
        return redirect("/login")

    result = None

    if request.method == "POST":
        user_goal = request.form.get("role", "").strip()
        resume_text = request.form.get("resume", "").strip()
        file = request.files.get("file")          # name="file" in dashboard.html

        error = None
        if file and file.filename:
            try:
                resume_text = extract_text(file).strip()
            except Exception as e:
                error = f"File error: {e}"

        if error:
            result = {"error": error}
        elif not resume_text:
            result = {"error": "Paste your resume or upload a file."}
        elif user_goal:
            result = analyze_resume(resume_text, user_goal)

            # save to DB only when the analysis worked
            if not result.get("error"):
                db = SessionLocal()
                try:
                    user = db.query(models.User).filter_by(email=session["user"]).first()
                    report = models.Reports(
                        user_id=user.id,
                        resume_text=resume_text,
                        result=json.dumps(result),
                    )
                    db.add(report)
                    db.commit()
                finally:
                    db.close()

    # runs for GET and POST
    return render_template("dashboard.html", user=session["user"], result=result)


# ---------- history ----------
@app.route("/history")
def history():
    if "user" not in session:
        return redirect("/login")

    db = SessionLocal()
    try:
        user = db.query(models.User).filter_by(email=session["user"]).first()
        reports = (
            db.query(models.Reports)
            .filter_by(user_id=user.id)
            .order_by(models.Reports.id.desc())
            .all()
        )

        parsed_reports = []
        for r in reports:
            try:
                data = json.loads(r.result)
            except (TypeError, ValueError):
                data = {}

            parsed_reports.append({
                "resume": r.resume_text or "",
                "skills": data.get("skills", []),
                "missing_skills": data.get("missing_skills", []),
                "roadmap": data.get("roadmap", []),
                "interview_questions": data.get("interview_questions", []),
            })

        return render_template("history.html", reports=parsed_reports)
    finally:
        db.close()


# ---------- logout ----------
@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")


if __name__ == "__main__":
    app.run(debug=True)
