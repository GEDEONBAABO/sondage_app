from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user

from extensions import db
from models import Survey, Question, Response, Answer, Choice

responses_bp = Blueprint("responses", __name__, url_prefix="/s")


@responses_bp.route("/<slug>", methods=["GET", "POST"])
def repondre(slug):
    sondage = Survey.query.filter_by(slug_public=slug).first_or_404()

    if not sondage.est_actif:
        return render_template("surveys/clos.html", sondage=sondage)

    if not sondage.autorise_anonyme and not current_user.is_authenticated:
        flash("Ce sondage nécessite un compte pour y répondre.", "warning")
        return redirect(url_for("auth.login", next=request.path))

    questions = sondage.questions  # déjà triées par ordre (relation)

    def est_visible(question, submitted):
        rule = question.conditional_rule
        if not rule:
            return True
        valeur_source = submitted.get(rule.question_source_id)
        return valeur_source == str(rule.choice_source_id)

    if request.method == "POST":
        submitted = {}
        for q in questions:
            if q.type == Question.TYPE_MULTIPLE:
                submitted[q.id] = request.form.getlist(f"q_{q.id}")
            elif q.type == Question.TYPE_UNIQUE:
                submitted[q.id] = request.form.get(f"q_{q.id}", "")
            else:
                submitted[q.id] = request.form.get(f"q_{q.id}", "").strip()

        erreurs = []
        for q in questions:
            if not est_visible(q, submitted):
                continue
            valeur = submitted.get(q.id)
            est_vide = (not valeur) if q.type != Question.TYPE_MULTIPLE else len(valeur) == 0
            if q.obligatoire and est_vide:
                erreurs.append(f"La question « {q.texte} » est obligatoire.")

        if erreurs:
            for e in erreurs:
                flash(e, "danger")
            return render_template(
                "surveys/repondre.html",
                sondage=sondage,
                questions=questions,
                valeurs=submitted,
            )

        reponse = Response(
            survey_id=sondage.id,
            user_id=current_user.id if current_user.is_authenticated else None,
        )
        db.session.add(reponse)
        db.session.flush()

        for q in questions:
            if not est_visible(q, submitted):
                continue
            valeur = submitted.get(q.id)

            if q.type == Question.TYPE_UNIQUE:
                if valeur:
                    db.session.add(
                        Answer(
                            response_id=reponse.id,
                            question_id=q.id,
                            choice_id=int(valeur),
                        )
                    )
            elif q.type == Question.TYPE_MULTIPLE:
                if valeur:
                    answer = Answer(response_id=reponse.id, question_id=q.id)
                    db.session.add(answer)
                    db.session.flush()
                    choix = Choice.query.filter(Choice.id.in_([int(v) for v in valeur])).all()
                    answer.choices_multiples = choix
            else:
                if valeur:
                    db.session.add(
                        Answer(
                            response_id=reponse.id,
                            question_id=q.id,
                            texte_libre=valeur,
                        )
                    )

        db.session.commit()
        return render_template("surveys/merci.html", sondage=sondage)

    return render_template(
        "surveys/repondre.html", sondage=sondage, questions=questions, valeurs={}
    )
