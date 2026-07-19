from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user

from extensions import db
from models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/inscription", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("surveys.mes_sondages"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")

        erreur = None
        if not email or not password:
            erreur = "Email et mot de passe sont obligatoires."
        elif password != password_confirm:
            erreur = "Les mots de passe ne correspondent pas."
        elif len(password) < 6:
            erreur = "Le mot de passe doit contenir au moins 6 caractères."
        elif User.query.filter_by(email=email).first() is not None:
            erreur = "Un compte existe déjà avec cet email."

        if erreur:
            flash(erreur, "danger")
            return render_template("auth/register.html", email=email)

        user = User(email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Compte créé avec succès, bienvenue !", "success")
        return redirect(url_for("surveys.mes_sondages"))

    return render_template("auth/register.html")


@auth_bp.route("/connexion", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("surveys.mes_sondages"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(password):
            flash("Email ou mot de passe incorrect.", "danger")
            return render_template("auth/login.html", email=email)

        login_user(user)
        flash("Connexion réussie.", "success")

        next_page = request.args.get("next")
        return redirect(next_page or url_for("surveys.mes_sondages"))

    return render_template("auth/login.html")


@auth_bp.route("/deconnexion")
@login_required
def logout():
    logout_user()
    flash("Vous avez été déconnecté.", "info")
    return redirect(url_for("auth.login"))
