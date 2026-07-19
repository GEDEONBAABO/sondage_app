import json
from datetime import datetime, time

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user

from extensions import db
from models import Survey, Question, Choice, ConditionalRule, Answer

surveys_bp = Blueprint("surveys", __name__, url_prefix="/sondages")


def _valider_questions(questions_data):
    """Valide la liste de questions (texte, choix, conditions). Retourne une liste d'erreurs."""
    erreurs = []

    if not questions_data:
        erreurs.append("Ajoute au moins une question.")

    for i, q in enumerate(questions_data, start=1):
        if not q.get("texte", "").strip():
            erreurs.append(f"La question {i} n'a pas de texte.")
        if q.get("type") in (Question.TYPE_UNIQUE, Question.TYPE_MULTIPLE):
            choix = [c for c in q.get("choices", []) if c.strip()]
            if len(choix) < 2:
                erreurs.append(
                    f"La question {i} ({q.get('texte', '')[:30]}) doit avoir au moins 2 choix."
                )

    qids_vus = []
    for i, q in enumerate(questions_data, start=1):
        condition = q.get("condition")
        if condition:
            source_qid = condition.get("source_qid")
            choice_texte = condition.get("choice_texte", "").strip()
            source_q = next(
                (sq for sq in questions_data if sq.get("qid") == source_qid), None
            )
            if source_qid not in qids_vus or source_q is None:
                erreurs.append(
                    f"La condition de la question {i} référence une question invalide ou postérieure."
                )
            elif choice_texte not in [c.strip() for c in source_q.get("choices", [])]:
                erreurs.append(
                    f"La condition de la question {i} référence un choix qui n'existe plus."
                )
        qids_vus.append(q.get("qid"))

    return erreurs


def _creer_questions(sondage, questions_data):
    """Crée les questions/choix/règles conditionnelles pour un sondage (déjà en base)."""
    qid_to_question = {}
    qid_to_choices = {}  # qid -> {texte: Choice}

    for ordre, q in enumerate(questions_data):
        question = Question(
            survey_id=sondage.id,
            texte=q["texte"].strip(),
            type=q.get("type", Question.TYPE_UNIQUE),
            ordre=ordre,
            obligatoire=bool(q.get("obligatoire", True)),
        )
        db.session.add(question)
        db.session.flush()

        qid_to_question[q.get("qid")] = question
        qid_to_choices[q.get("qid")] = {}

        if question.type in (Question.TYPE_UNIQUE, Question.TYPE_MULTIPLE):
            for c_ordre, choix_texte in enumerate(q.get("choices", [])):
                if choix_texte.strip():
                    choice = Choice(
                        question_id=question.id,
                        texte=choix_texte.strip(),
                        ordre=c_ordre,
                    )
                    db.session.add(choice)
                    db.session.flush()
                    qid_to_choices[q.get("qid")][choix_texte.strip()] = choice

    # 2e passe : créer les règles conditionnelles maintenant que toutes
    # les questions et tous les choix ont un id réel en base.
    for q in questions_data:
        condition = q.get("condition")
        if condition:
            cible = qid_to_question.get(q.get("qid"))
            source = qid_to_question.get(condition.get("source_qid"))
            choix_source = qid_to_choices.get(condition.get("source_qid"), {}).get(
                condition.get("choice_texte", "").strip()
            )
            if cible and source and choix_source:
                db.session.add(
                    ConditionalRule(
                        question_id=cible.id,
                        question_source_id=source.id,
                        choice_source_id=choix_source.id,
                    )
                )


@surveys_bp.route("/")
@login_required
def mes_sondages():
    sondages = (
        Survey.query.filter_by(owner_id=current_user.id)
        .order_by(Survey.date_creation.desc())
        .all()
    )
    return render_template(
        "surveys/liste.html", sondages=sondages, base_url=request.host_url
    )


@surveys_bp.route("/nouveau", methods=["GET", "POST"])
@login_required
def creer_sondage():
    if request.method == "POST":
        titre = request.form.get("titre", "").strip()
        description = request.form.get("description", "").strip()
        autorise_anonyme = "autorise_anonyme" in request.form
        date_expiration_str = request.form.get("date_expiration", "").strip()
        questions_json = request.form.get("questions_json", "[]")

        erreurs = []
        if not titre:
            erreurs.append("Le titre du sondage est obligatoire.")

        try:
            questions_data = json.loads(questions_json)
        except (ValueError, TypeError):
            questions_data = []

        erreurs += _valider_questions(questions_data)

        date_expiration = None
        if date_expiration_str:
            try:
                date_only = datetime.strptime(date_expiration_str, "%Y-%m-%d").date()
                date_expiration = datetime.combine(date_only, time(23, 59, 59))
            except ValueError:
                erreurs.append("Date d'expiration invalide.")

        if erreurs:
            for e in erreurs:
                flash(e, "danger")
            return render_template(
                "surveys/creer.html",
                titre=titre,
                description=description,
                autorise_anonyme=autorise_anonyme,
                date_expiration=date_expiration_str,
                questions_json=questions_json,
            )

        sondage = Survey(
            titre=titre,
            description=description,
            owner_id=current_user.id,
            autorise_anonyme=autorise_anonyme,
            date_expiration=date_expiration,
        )
        db.session.add(sondage)
        db.session.flush()  # pour obtenir sondage.id avant le commit final

        _creer_questions(sondage, questions_data)

        db.session.commit()
        flash(
            f"Sondage « {sondage.titre} » créé avec succès ! Lien de partage généré.",
            "success",
        )
        return redirect(url_for("surveys.mes_sondages"))

    return render_template("surveys/creer.html")


@surveys_bp.route("/<int:survey_id>/modifier", methods=["GET", "POST"])
@login_required
def modifier_sondage(survey_id):
    sondage = Survey.query.filter_by(
        id=survey_id, owner_id=current_user.id
    ).first_or_404()

    # Sert uniquement à afficher un avertissement non bloquant : l'édition des
    # questions reste toujours possible (comme Google Forms / KoboToolbox),
    # même si le sondage a déjà des réponses.
    a_des_reponses = sondage.nombre_reponses > 0

    if request.method == "POST":
        titre = request.form.get("titre", "").strip()
        description = request.form.get("description", "").strip()
        autorise_anonyme = "autorise_anonyme" in request.form
        date_expiration_str = request.form.get("date_expiration", "").strip()
        questions_json = request.form.get("questions_json", "[]")

        erreurs = []
        if not titre:
            erreurs.append("Le titre du sondage est obligatoire.")

        try:
            questions_data = json.loads(questions_json)
        except (ValueError, TypeError):
            questions_data = []
        erreurs += _valider_questions(questions_data)

        date_expiration = None
        if date_expiration_str:
            try:
                date_only = datetime.strptime(date_expiration_str, "%Y-%m-%d").date()
                date_expiration = datetime.combine(date_only, time(23, 59, 59))
            except ValueError:
                erreurs.append("Date d'expiration invalide.")

        if erreurs:
            for e in erreurs:
                flash(e, "danger")
            return render_template(
                "surveys/creer.html",
                sondage=sondage,
                a_des_reponses=a_des_reponses,
                titre=titre,
                description=description,
                autorise_anonyme=autorise_anonyme,
                date_expiration=date_expiration_str,
                questions_json=questions_json,
            )

        sondage.titre = titre
        sondage.description = description
        sondage.autorise_anonyme = autorise_anonyme
        sondage.date_expiration = date_expiration

        question_ids = [q.id for q in sondage.questions]
        if question_ids:
            # On nettoie d'abord les réponses déjà données à ces questions
            # (les choix cochés associés partent avec, via la cascade ORM),
            # puis les règles conditionnelles, puis les questions elles-mêmes.
            anciennes_reponses = Answer.query.filter(
                Answer.question_id.in_(question_ids)
            ).all()
            for a in anciennes_reponses:
                db.session.delete(a)
            db.session.flush()

            ConditionalRule.query.filter(
                db.or_(
                    ConditionalRule.question_id.in_(question_ids),
                    ConditionalRule.question_source_id.in_(question_ids),
                )
            ).delete(synchronize_session=False)
            db.session.flush()

            for q in list(sondage.questions):
                db.session.delete(q)
            db.session.flush()

        _creer_questions(sondage, questions_data)

        db.session.commit()
        flash(f"Sondage « {sondage.titre} » mis à jour.", "success")
        return redirect(url_for("surveys.mes_sondages"))

    # GET : préparer les questions existantes au format attendu par le
    # constructeur JS (qid stable basé sur l'id réel en base).
    questions_prefill = []
    for q in sondage.questions:
        condition = None
        if q.conditional_rule:
            condition = {
                "source_qid": f"db{q.conditional_rule.question_source_id}",
                "choice_texte": q.conditional_rule.choice_source.texte,
            }
        questions_prefill.append(
            {
                "qid": f"db{q.id}",
                "texte": q.texte,
                "type": q.type,
                "obligatoire": q.obligatoire,
                "choices": [c.texte for c in q.choices],
                "condition": condition,
            }
        )

    return render_template(
        "surveys/creer.html",
        sondage=sondage,
        a_des_reponses=a_des_reponses,
        titre=sondage.titre,
        description=sondage.description,
        autorise_anonyme=sondage.autorise_anonyme,
        date_expiration=(
            sondage.date_expiration.strftime("%Y-%m-%d")
            if sondage.date_expiration
            else ""
        ),
        questions_json=json.dumps(questions_prefill),
    )


@surveys_bp.route("/<int:survey_id>/basculer-statut", methods=["POST"])
@login_required
def basculer_statut(survey_id):
    sondage = Survey.query.filter_by(
        id=survey_id, owner_id=current_user.id
    ).first_or_404()
    sondage.statut = "clos" if sondage.statut == "actif" else "actif"
    db.session.commit()
    flash(f"Sondage « {sondage.titre} » : statut mis à jour ({sondage.statut}).", "info")
    return redirect(url_for("surveys.mes_sondages"))


@surveys_bp.route("/<int:survey_id>/supprimer", methods=["POST"])
@login_required
def supprimer_sondage(survey_id):
    sondage = Survey.query.filter_by(
        id=survey_id, owner_id=current_user.id
    ).first_or_404()
    titre = sondage.titre
    db.session.delete(sondage)
    db.session.commit()
    flash(f"Sondage « {titre} » supprimé.", "info")
    return redirect(url_for("surveys.mes_sondages"))
