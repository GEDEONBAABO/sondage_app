import uuid
from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


def generate_slug():
    """Génère un identifiant public court pour le lien de partage d'un sondage."""
    return uuid.uuid4().hex[:10]


# ---------------------------------------------------------------------------
# Utilisateur
# ---------------------------------------------------------------------------
class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)

    surveys = db.relationship(
        "Survey", backref="owner", lazy=True, cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.email}>"


# ---------------------------------------------------------------------------
# Sondage
# ---------------------------------------------------------------------------
class Survey(db.Model):
    __tablename__ = "surveys"

    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    slug_public = db.Column(
        db.String(20), unique=True, nullable=False, default=generate_slug, index=True
    )

    # statut : "actif" ou "clos" (peut aussi être calculé via date_expiration)
    statut = db.Column(db.String(20), nullable=False, default="actif")
    date_expiration = db.Column(db.DateTime, nullable=True)
    autorise_anonyme = db.Column(db.Boolean, default=True)

    date_creation = db.Column(db.DateTime, default=datetime.utcnow)

    questions = db.relationship(
        "Question",
        backref="survey",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="Question.ordre",
    )
    responses = db.relationship(
        "Response", backref="survey", lazy=True, cascade="all, delete-orphan"
    )

    @property
    def est_actif(self):
        """Un sondage est actif si son statut l'indique ET qu'il n'a pas expiré."""
        if self.statut != "actif":
            return False
        if self.date_expiration and datetime.utcnow() > self.date_expiration:
            return False
        return True

    @property
    def nombre_reponses(self):
        return len(self.responses)

    def __repr__(self):
        return f"<Survey {self.titre}>"


# ---------------------------------------------------------------------------
# Question
# ---------------------------------------------------------------------------
class Question(db.Model):
    __tablename__ = "questions"

    TYPE_UNIQUE = "unique"
    TYPE_MULTIPLE = "multiple"
    TYPE_TEXTE_LIBRE = "texte_libre"
    TYPES = [TYPE_UNIQUE, TYPE_MULTIPLE, TYPE_TEXTE_LIBRE]

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey("surveys.id"), nullable=False)
    texte = db.Column(db.String(500), nullable=False)
    type = db.Column(db.String(20), nullable=False, default=TYPE_UNIQUE)
    ordre = db.Column(db.Integer, nullable=False, default=0)
    obligatoire = db.Column(db.Boolean, default=True)

    choices = db.relationship(
        "Choice",
        backref="question",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="Choice.ordre",
        foreign_keys="Choice.question_id",
    )

    # Règle conditionnelle qui contrôle l'affichage de CETTE question
    # (None si la question est toujours affichée)
    conditional_rule = db.relationship(
        "ConditionalRule",
        backref="question_cible",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="ConditionalRule.question_id",
    )

    def __repr__(self):
        return f"<Question {self.texte[:30]}>"


# ---------------------------------------------------------------------------
# Choix de réponse (pour questions à choix unique/multiple)
# ---------------------------------------------------------------------------
class Choice(db.Model):
    __tablename__ = "choices"

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)
    texte = db.Column(db.String(255), nullable=False)
    ordre = db.Column(db.Integer, nullable=False, default=0)

    def __repr__(self):
        return f"<Choice {self.texte}>"


# ---------------------------------------------------------------------------
# Règle conditionnelle : "afficher Q5 seulement si réponse à Q3 = Oui"
# ---------------------------------------------------------------------------
class ConditionalRule(db.Model):
    __tablename__ = "conditional_rules"

    id = db.Column(db.Integer, primary_key=True)

    # La question qui sera affichée/masquée selon la règle (ex: Q5)
    question_id = db.Column(
        db.Integer, db.ForeignKey("questions.id"), nullable=False, unique=True
    )

    # La question source dont on regarde la réponse (ex: Q3)
    question_source_id = db.Column(
        db.Integer, db.ForeignKey("questions.id"), nullable=False
    )

    # Le choix qui déclenche l'affichage (ex: "Oui")
    choice_source_id = db.Column(
        db.Integer, db.ForeignKey("choices.id"), nullable=False
    )

    question_source = db.relationship(
        "Question", foreign_keys=[question_source_id]
    )
    choice_source = db.relationship("Choice", foreign_keys=[choice_source_id])


# ---------------------------------------------------------------------------
# Réponse (une soumission complète au sondage)
# ---------------------------------------------------------------------------
class Response(db.Model):
    __tablename__ = "responses"

    id = db.Column(db.Integer, primary_key=True)
    survey_id = db.Column(db.Integer, db.ForeignKey("surveys.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    date_soumission = db.Column(db.DateTime, default=datetime.utcnow)

    answers = db.relationship(
        "Answer", backref="response", lazy=True, cascade="all, delete-orphan"
    )


# ---------------------------------------------------------------------------
# Réponse à une question précise
# ---------------------------------------------------------------------------
class Answer(db.Model):
    __tablename__ = "answers"

    id = db.Column(db.Integer, primary_key=True)
    response_id = db.Column(db.Integer, db.ForeignKey("responses.id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False)

    # Pour choix unique
    choice_id = db.Column(db.Integer, db.ForeignKey("choices.id"), nullable=True)
    # Pour texte libre
    texte_libre = db.Column(db.Text, nullable=True)

    question = db.relationship("Question")
    choice = db.relationship("Choice")  # utilisé pour le type "unique"

    # utilisé pour le type "multiple" (plusieurs choix cochés)
    choices_multiples = db.relationship(
        "Choice", secondary="answer_choices", lazy="subquery"
    )


# ---------------------------------------------------------------------------
# Table d'association pour les questions à choix MULTIPLE
# (une réponse peut cocher plusieurs choix pour une même question)
# ---------------------------------------------------------------------------
answer_choices = db.Table(
    "answer_choices",
    db.Column("answer_id", db.Integer, db.ForeignKey("answers.id"), primary_key=True),
    db.Column("choice_id", db.Integer, db.ForeignKey("choices.id"), primary_key=True),
)
