from __future__ import annotations

import os
from pathlib import Path
from datetime import datetime
from typing import Optional

from flask import Flask, render_template, redirect, url_for, flash, request, abort, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user, login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "site.db"
DOWNLOADS_DIR = BASE_DIR / "static" / "downloads"

ALLOWED_UPLOAD_EXTENSIONS = {
    "zip", "rar", "7z", "pdf", "png", "jpg", "jpeg", "webp", "txt", "md",
    "exe", "apk", "jar"
}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "troque-esta-chave-em-producao")
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH.as_posix()}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 250  # 250MB

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id: str) -> Optional[User]:
    try:
        return db.session.get(User, int(user_id))
    except Exception:
        return None


def init_db() -> None:
    """Create DB and seed an admin if none exists."""
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    db.create_all()

    # Create default admin if not exists
    if not User.query.filter_by(is_admin=True).first():
        admin = User(username="admin", is_admin=True)
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.commit()
        print("✅ Admin criado: user=admin senha=admin123 (troque depois!)")


@app.before_request
def _ensure_db():
    # For simple deployments: ensure db exists without extra commands
    if not DB_PATH.exists():
        with app.app_context():
            init_db()


def human_size(num: int) -> str:
    step = 1024.0
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if num < step:
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= step
    return f"{num:.1f} PB"


def list_downloads():
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(DOWNLOADS_DIR.iterdir(), key=lambda x: x.name.lower()):
        if p.is_file():
            files.append({"name": p.name, "size": human_size(p.stat().st_size)})
    return files


def require_admin():
    if not current_user.is_authenticated or not getattr(current_user, "is_admin", False):
        abort(403)


def allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_UPLOAD_EXTENSIONS


@app.get("/")
def index():
    files = list_downloads()
    return render_template("index.html", files=files)

@app.get("/sobre")
def about():
    return render_template("about.html")


@app.get("/downloads")
@login_required
def downloads():
    q = (request.args.get("q") or "").strip().lower()
    files = list_downloads()
    if q:
        files = [f for f in files if q in f["name"].lower()]
    return render_template("downloads.html", files=files, q=q)


@app.get("/download/<path:filename>")
@login_required
def download_file(filename: str):
    # Block traversal and hidden files
    if "/" in filename or "\\" in filename or filename.startswith("."):
        abort(404)

    full_path = DOWNLOADS_DIR / filename
    if not full_path.exists() or not full_path.is_file():
        abort(404)

    return send_from_directory(DOWNLOADS_DIR, filename, as_attachment=True)


@app.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("downloads"))
    return render_template("auth_login.html")


@app.post("/login")
def login_post():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        flash("Usuário ou senha inválidos.", "danger")
        return redirect(url_for("login"))

    login_user(user)
    flash("Logado com sucesso!", "success")
    return redirect(url_for("downloads"))


@app.get("/registrar")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("downloads"))
    return render_template("auth_register.html")


@app.post("/registrar")
def register_post():
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    password2 = request.form.get("password2") or ""

    if len(username) < 3 or len(username) > 40:
        flash("Username precisa ter entre 3 e 40 caracteres.", "warning")
        return redirect(url_for("register"))

    if password != password2:
        flash("As senhas não conferem.", "warning")
        return redirect(url_for("register"))

    if len(password) < 6:
        flash("Senha muito curta (mínimo 6).", "warning")
        return redirect(url_for("register"))

    if User.query.filter_by(username=username).first():
        flash("Esse usuário já existe.", "warning")
        return redirect(url_for("register"))

    user = User(username=username, is_admin=False)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    flash("Conta criada! Faça login.", "success")
    return redirect(url_for("login"))


@app.post("/logout")
@login_required
def logout():
    logout_user()
    flash("Você saiu da conta.", "info")
    return redirect(url_for("index"))



@app.get("/trocar-senha")
@login_required
def change_password():
    return render_template("auth_change_password.html")


@app.post("/trocar-senha")
@login_required
def change_password_post():
    current_password = request.form.get("current_password") or ""
    new_password = request.form.get("new_password") or ""
    new_password2 = request.form.get("new_password2") or ""

    if not current_user.check_password(current_password):
        flash("Senha atual incorreta.", "danger")
        return redirect(url_for("change_password"))

    if new_password != new_password2:
        flash("A confirmação não confere.", "warning")
        return redirect(url_for("change_password"))

    if len(new_password) < 6:
        flash("Senha muito curta (mínimo 6).", "warning")
        return redirect(url_for("change_password"))

    # Optional: prevent reusing same password (not perfect but ok)
    if current_user.check_password(new_password):
        flash("A nova senha não pode ser igual à atual.", "warning")
        return redirect(url_for("change_password"))

    current_user.set_password(new_password)
    db.session.commit()

    flash("Senha atualizada com sucesso!", "success")
    return redirect(url_for("downloads"))

# ---------------------- ADMIN ----------------------

@app.get("/admin")
@login_required
def admin_dashboard():
    require_admin()
    files = list_downloads()
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin_dashboard.html", files=files, users=users)


@app.post("/admin/upload")
@login_required
def admin_upload():
    require_admin()

    if "file" not in request.files:
        flash("Nenhum arquivo enviado.", "warning")
        return redirect(url_for("admin_dashboard"))

    f = request.files["file"]
    if not f or f.filename == "":
        flash("Selecione um arquivo.", "warning")
        return redirect(url_for("admin_dashboard"))

    filename = secure_filename(f.filename)
    if not allowed_file(filename):
        flash("Extensão não permitida.", "danger")
        return redirect(url_for("admin_dashboard"))

    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    target = DOWNLOADS_DIR / filename
    f.save(target)

    flash(f"Upload concluído: {filename}", "success")
    return redirect(url_for("admin_dashboard"))


@app.post("/admin/delete_file")
@login_required
def admin_delete_file():
    require_admin()
    filename = request.form.get("filename") or ""
    if "/" in filename or "\\" in filename or filename.startswith("."):
        abort(400)

    target = DOWNLOADS_DIR / filename
    if target.exists() and target.is_file():
        target.unlink()
        flash(f"Arquivo removido: {filename}", "info")
    else:
        flash("Arquivo não encontrado.", "warning")

    return redirect(url_for("admin_dashboard"))


@app.post("/admin/user/toggle_admin")
@login_required
def admin_toggle_admin():
    require_admin()
    user_id = request.form.get("user_id", type=int)
    if not user_id:
        abort(400)

    user = db.session.get(User, user_id)
    if not user:
        flash("Usuário não encontrado.", "warning")
        return redirect(url_for("admin_dashboard"))

    # prevent removing admin from yourself accidentally
    if user.id == current_user.id and user.is_admin:
        flash("Você não pode remover seu próprio admin.", "warning")
        return redirect(url_for("admin_dashboard"))

    user.is_admin = not user.is_admin
    db.session.commit()
    flash(f"Permissão admin atualizada para {user.username}.", "success")
    return redirect(url_for("admin_dashboard"))


@app.post("/admin/user/reset_password")
@login_required
def admin_reset_password():
    require_admin()
    user_id = request.form.get("user_id", type=int)
    new_password = request.form.get("new_password") or ""

    if not user_id or len(new_password) < 6:
        flash("Senha nova inválida (mínimo 6).", "warning")
        return redirect(url_for("admin_dashboard"))

    user = db.session.get(User, user_id)
    if not user:
        flash("Usuário não encontrado.", "warning")
        return redirect(url_for("admin_dashboard"))

    user.set_password(new_password)
    db.session.commit()
    flash(f"Senha redefinida para {user.username}.", "info")
    return redirect(url_for("admin_dashboard"))


@app.post("/admin/user/delete")
@login_required
def admin_delete_user():
    require_admin()
    user_id = request.form.get("user_id", type=int)
    if not user_id:
        abort(400)

    if user_id == current_user.id:
        flash("Você não pode apagar sua própria conta.", "warning")
        return redirect(url_for("admin_dashboard"))

    user = db.session.get(User, user_id)
    if not user:
        flash("Usuário não encontrado.", "warning")
        return redirect(url_for("admin_dashboard"))

    db.session.delete(user)
    db.session.commit()
    flash(f"Usuário apagado: {user.username}", "info")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    # dev server
    app.run(host="0.0.0.0", port=5000, debug=True)
