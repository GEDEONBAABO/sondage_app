import csv
import io

from flask import Blueprint, render_template, Response as FlaskResponse
from flask_login import login_required, current_user

from models import Survey, Question, Answer

results_bp = Blueprint("results", __name__, url_prefix="/sondages")


def _get_sondage_ou_404(survey_id):
    return Survey.query.filter_by(
        id=survey_id, owner_id=current_user.id
    ).first_or_404()


@results_bp.route("/<int:survey_id>/resultats")
@login_required
def resultats(survey_id):
    sondage = _get_sondage_ou_404(survey_id)

    stats = []
    for q in sondage.questions:
        if q.type in (Question.TYPE_UNIQUE, Question.TYPE_MULTIPLE):
            counts = {c.texte: 0 for c in q.choices}
            answers = Answer.query.filter_by(question_id=q.id).all()
            if q.type == Question.TYPE_UNIQUE:
                for a in answers:
                    if a.choice and a.choice.texte in counts:
                        counts[a.choice.texte] += 1
            else:
                for a in answers:
                    for c in a.choices_multiples:
                        if c.texte in counts:
                            counts[c.texte] += 1
            stats.append(
                {
                    "question": q,
                    "type": q.type,
                    "labels": list(counts.keys()),
                    "valeurs": list(counts.values()),
                    "total": sum(counts.values()),
                }
            )
        else:
            answers = Answer.query.filter_by(question_id=q.id).all()
            textes = [a.texte_libre for a in answers if a.texte_libre]
            stats.append({"question": q, "type": q.type, "textes": textes})

    chart_data = [
        {
            "question_id": s["question"].id,
            "type": s["type"],
            "labels": s["labels"],
            "valeurs": s["valeurs"],
        }
        for s in stats
        if s["type"] in (Question.TYPE_UNIQUE, Question.TYPE_MULTIPLE)
    ]

    return render_template(
        "surveys/resultats.html", sondage=sondage, stats=stats, chart_data=chart_data
    )


@results_bp.route("/<int:survey_id>/export.csv")
@login_required
def export_csv(survey_id):
    sondage = _get_sondage_ou_404(survey_id)
    questions = sondage.questions

    buffer = io.StringIO()
    writer = csv.writer(buffer)

    entetes = ["date_soumission"] + [q.texte for q in questions]
    writer.writerow(entetes)

    for reponse in sondage.responses:
        ligne = [reponse.date_soumission.strftime("%Y-%m-%d %H:%M:%S")]
        answers_par_question = {a.question_id: a for a in reponse.answers}

        for q in questions:
            a = answers_par_question.get(q.id)
            if a is None:
                ligne.append("")
            elif q.type == Question.TYPE_UNIQUE:
                ligne.append(a.choice.texte if a.choice else "")
            elif q.type == Question.TYPE_MULTIPLE:
                ligne.append("; ".join(c.texte for c in a.choices_multiples))
            else:
                ligne.append(a.texte_libre or "")
        writer.writerow(ligne)

    csv_data = buffer.getvalue()
    buffer.close()

    nom_fichier = f"resultats_{sondage.slug_public}.csv"
    return FlaskResponse(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={nom_fichier}"},
    )
