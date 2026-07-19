// Constructeur de questions dynamique pour la création de sondage
// Les données sont sérialisées en JSON dans le champ caché "questions_json" avant soumission.
// Chaque question a un identifiant client stable (qid) qui sert à référencer les conditions
// d'affichage ("afficher cette question seulement si la question X = tel choix").

let qidCounter = 0;

function creerBlocQuestion(donnees = null) {
    const qid = (donnees && donnees.qid) ? donnees.qid : "q" + (qidCounter++);
    const div = document.createElement("div");
    div.className = "card mb-3 question-bloc";
    div.dataset.qid = qid;

    div.innerHTML = `
        <div class="card-body">
            <div class="d-flex justify-content-between align-items-start mb-2">
                <h6 class="mb-0 question-titre"><i class="fa-solid fa-circle-question"></i> Question</h6>
                <button type="button" class="btn btn-sm btn-outline-danger btn-supprimer-question">
                    <i class="fa-solid fa-trash"></i> Supprimer
                </button>
            </div>
            <div class="mb-2">
                <label class="form-label">Texte de la question</label>
                <input type="text" class="form-control question-texte" required
                       value="${donnees ? escapeHtml(donnees.texte) : ""}">
            </div>
            <div class="row g-2 mb-2">
                <div class="col-md-6">
                    <label class="form-label">Type de question</label>
                    <select class="form-select question-type">
                        <option value="unique">Choix unique</option>
                        <option value="multiple">Choix multiple</option>
                        <option value="texte_libre">Texte libre</option>
                    </select>
                </div>
                <div class="col-md-6 d-flex align-items-end">
                    <div class="form-check">
                        <input type="checkbox" class="form-check-input question-obligatoire" checked>
                        <label class="form-check-label">Obligatoire</label>
                    </div>
                </div>
            </div>
            <div class="choices-container mb-3">
                <label class="form-label">Choix de réponse</label>
                <div class="choices-list"></div>
                <button type="button" class="btn btn-sm btn-outline-secondary btn-ajouter-choix mt-1">
                    <i class="fa-solid fa-plus"></i> Ajouter un choix
                </button>
            </div>
            <div class="condition-container border-top pt-2">
                <div class="form-check form-switch mb-2">
                    <input type="checkbox" class="form-check-input condition-active">
                    <label class="form-check-label">
                        <i class="fa-solid fa-code-branch"></i> Afficher seulement sous condition
                    </label>
                </div>
                <div class="condition-champs d-none row g-2">
                    <div class="col-md-6">
                        <label class="form-label small">Si la réponse à la question</label>
                        <select class="form-select form-select-sm condition-source"></select>
                    </div>
                    <div class="col-md-6">
                        <label class="form-label small">est égale à</label>
                        <select class="form-select form-select-sm condition-choix"></select>
                    </div>
                </div>
            </div>
        </div>
    `;

    document.getElementById("questions-container").appendChild(div);

    const selectType = div.querySelector(".question-type");
    const choicesContainer = div.querySelector(".choices-container");
    const conditionActive = div.querySelector(".condition-active");
    const conditionChamps = div.querySelector(".condition-champs");
    const conditionSource = div.querySelector(".condition-source");
    const conditionChoix = div.querySelector(".condition-choix");

    selectType.addEventListener("change", () => {
        toggleChoicesVisibility(selectType, choicesContainer);
        refreshConditionSelects();
    });

    div.querySelector(".btn-ajouter-choix").addEventListener("click", () => {
        ajouterChoix(div.querySelector(".choices-list"));
        refreshConditionSelects();
    });

    div.querySelector(".btn-supprimer-question").addEventListener("click", () => {
        div.remove();
        refreshConditionSelects();
    });

    conditionActive.addEventListener("change", () => {
        conditionChamps.classList.toggle("d-none", !conditionActive.checked);
    });

    conditionSource.addEventListener("change", () => {
        remplirChoixCondition(conditionSource.value, conditionChoix);
    });

    if (donnees) {
        selectType.value = donnees.type || "unique";
        div.querySelector(".question-obligatoire").checked = donnees.obligatoire !== false;
        (donnees.choices || []).forEach((texte) => {
            ajouterChoix(div.querySelector(".choices-list"), texte);
        });
    } else {
        ajouterChoix(div.querySelector(".choices-list"));
        ajouterChoix(div.querySelector(".choices-list"));
    }

    toggleChoicesVisibility(selectType, choicesContainer);
    refreshConditionSelects();

    if (donnees && donnees.condition) {
        conditionActive.checked = true;
        conditionChamps.classList.remove("d-none");
        conditionSource.value = donnees.condition.source_qid;
        remplirChoixCondition(donnees.condition.source_qid, conditionChoix);
        conditionChoix.value = donnees.condition.choice_texte;
    }
}

function toggleChoicesVisibility(selectType, choicesContainer) {
    choicesContainer.style.display = selectType.value === "texte_libre" ? "none" : "block";
}

function ajouterChoix(listeEl, valeur = "") {
    const ligne = document.createElement("div");
    ligne.className = "input-group input-group-sm mb-1";
    ligne.innerHTML = `
        <input type="text" class="form-control choix-texte" value="${escapeHtml(valeur)}" placeholder="Libellé du choix">
        <button type="button" class="btn btn-outline-danger btn-supprimer-choix"><i class="fa-solid fa-xmark"></i></button>
    `;
    ligne.querySelector(".btn-supprimer-choix").addEventListener("click", () => {
        ligne.remove();
        refreshConditionSelects();
    });
    listeEl.appendChild(ligne);
}

function renumeroterQuestions() {
    document.querySelectorAll(".question-bloc").forEach((bloc, i) => {
        bloc.querySelector(".question-titre").innerHTML =
            '<i class="fa-solid fa-circle-question"></i> Question ' + (i + 1);
    });
}

// Recalcule, pour chaque question, la liste des questions "sources" possibles
// (uniquement les questions à choix unique situées AVANT elle dans le formulaire).
function refreshConditionSelects() {
    renumeroterQuestions();
    const blocs = Array.from(document.querySelectorAll(".question-bloc"));

    blocs.forEach((bloc, index) => {
        const conditionSource = bloc.querySelector(".condition-source");
        const conditionChoix = bloc.querySelector(".condition-choix");
        const valeurActuelle = conditionSource.value;

        const questionsPrecedentes = blocs.slice(0, index).filter((b) => {
            return b.querySelector(".question-type").value === "unique";
        });

        conditionSource.innerHTML = '<option value="">-- choisir --</option>';
        questionsPrecedentes.forEach((b) => {
            const texte = b.querySelector(".question-texte").value || "Question sans titre";
            const opt = document.createElement("option");
            opt.value = b.dataset.qid;
            opt.textContent = texte.substring(0, 50);
            conditionSource.appendChild(opt);
        });

        const toggleWrapper = bloc.querySelector(".condition-container");
        if (questionsPrecedentes.length === 0) {
            bloc.querySelector(".condition-active").checked = false;
            bloc.querySelector(".condition-champs").classList.add("d-none");
            toggleWrapper.classList.add("d-none");
        } else {
            toggleWrapper.classList.remove("d-none");
            if ([...conditionSource.options].some((o) => o.value === valeurActuelle)) {
                conditionSource.value = valeurActuelle;
                remplirChoixCondition(valeurActuelle, conditionChoix);
            } else {
                conditionChoix.innerHTML = "";
            }
        }
    });
}

function remplirChoixCondition(sourceQid, selectChoixEl) {
    selectChoixEl.innerHTML = "";
    if (!sourceQid) return;
    const sourceBloc = document.querySelector(`.question-bloc[data-qid="${sourceQid}"]`);
    if (!sourceBloc) return;
    const choix = Array.from(sourceBloc.querySelectorAll(".choix-texte"))
        .map((input) => input.value)
        .filter((v) => v.trim() !== "");
    choix.forEach((texte) => {
        const opt = document.createElement("option");
        opt.value = texte;
        opt.textContent = texte;
        selectChoixEl.appendChild(opt);
    });
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

function collecterDonneesFormulaire() {
    const questions = [];
    document.querySelectorAll(".question-bloc").forEach((bloc) => {
        const texte = bloc.querySelector(".question-texte").value;
        const type = bloc.querySelector(".question-type").value;
        const obligatoire = bloc.querySelector(".question-obligatoire").checked;
        const choices = Array.from(bloc.querySelectorAll(".choix-texte"))
            .map((input) => input.value)
            .filter((v) => v.trim() !== "");

        let condition = null;
        const conditionActive = bloc.querySelector(".condition-active").checked;
        if (conditionActive) {
            const sourceQid = bloc.querySelector(".condition-source").value;
            const choiceTexte = bloc.querySelector(".condition-choix").value;
            if (sourceQid && choiceTexte) {
                condition = { source_qid: sourceQid, choice_texte: choiceTexte };
            }
        }

        questions.push({
            qid: bloc.dataset.qid,
            texte,
            type,
            obligatoire,
            choices,
            condition,
        });
    });
    return questions;
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("btn-ajouter-question").addEventListener("click", () => {
        creerBlocQuestion();
        refreshConditionSelects();
    });

    document.getElementById("form-creation-sondage").addEventListener("submit", (e) => {
        const questions = collecterDonneesFormulaire();
        if (questions.length === 0) {
            e.preventDefault();
            alert("Ajoute au moins une question avant de créer le sondage.");
            return;
        }
        document.getElementById("questions_json").value = JSON.stringify(questions);
    });

    const existantEl = document.getElementById("questions_json");
    const existant = existantEl ? existantEl.value : "";
    if (existant && existant !== "[]") {
        try {
            const questions = JSON.parse(existant);
            questions.forEach((q) => creerBlocQuestion(q));
        } catch (e) {
            creerBlocQuestion();
        }
    } else {
        creerBlocQuestion();
    }
    refreshConditionSelects();
});
