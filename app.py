from flask import Flask

from config import Config
from extensions import db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    # Import des modèles pour que SQLAlchemy les connaisse (create_all)
    import models  # noqa: F401

    @login_manager.user_loader
    def load_user(user_id):
        return models.User.query.get(int(user_id))

    # --- Blueprints (routes)
    from routes.auth import auth_bp
    from routes.surveys import surveys_bp
    from routes.responses import responses_bp
    from routes.results import results_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(surveys_bp)
    app.register_blueprint(responses_bp)
    app.register_blueprint(results_bp)

    with app.app_context():
        db.create_all()

    @app.route("/favicon.ico")
    def favicon():
        return "", 204

    from flask_login import current_user
    from flask import redirect, url_for

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("surveys.mes_sondages"))
        return redirect(url_for("auth.login"))

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
