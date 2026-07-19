# Système de sondage

Application web permettant de créer des sondages, générer un lien de partage,
collecter les réponses et visualiser les résultats (tableaux + graphiques).

## Installation

```bash
cd sondage_app
python -m venv venv
source venv/bin/activate      # sous Windows : venv\Scripts\activate
pip install -r requirements.txt
```

## Lancement

```bash
python app.py
```

L'application démarre sur **http://127.0.0.1:5000**. La base SQLite
(`sondage.db`) et toutes les tables sont créées automatiquement au premier
lancement.

## Fonctionnalités

- Inscription / connexion (Flask-Login)
- Création de sondages avec questions à choix unique, choix multiple ou texte libre
- Questions conditionnelles ("afficher Q5 seulement si réponse à Q3 = Oui")
- Génération automatique d'un lien de partage unique (`/s/<code>`)
- Remplissage du sondage avec ou sans compte (selon paramétrage du créateur)
- Date d'expiration automatique + clôture manuelle
- Visualisation des résultats : tableaux + graphiques (camembert / histogramme via Chart.js)
- Export des résultats en CSV

## Structure du projet

```
sondage_app/
├── app.py              # application factory
├── config.py            # configuration (base SQLite, clé secrète)
├── extensions.py         # instances SQLAlchemy / Flask-Login
├── models.py              # modèles de données
├── requirements.txt
├── routes/
│   ├── auth.py              # inscription / connexion
│   ├── surveys.py            # création, liste, statut des sondages
│   ├── responses.py           # remplissage public (avec logique conditionnelle)
│   └── results.py              # statistiques, graphiques, export CSV
├── templates/
│   ├── base.html
│   ├── auth/
│   └── surveys/
└── static/
    ├── css/
    └── js/survey_builder.js    # constructeur de questions dynamique (front)
```

## Note sur la clé secrète

Pour un déploiement en production, définis la variable d'environnement
`SECRET_KEY` (et éventuellement `DATABASE_URL`) plutôt que d'utiliser la
valeur par défaut de `config.py`.
