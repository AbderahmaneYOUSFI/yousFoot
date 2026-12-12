<div align="center">

# yousFoot

**Gestion d'un tournoi de football : équipes, joueurs, matchs, classement et recherche avancée.**

Test technique Scanlitt — développement full stack Python / Django

<br>

![Python](https://img.shields.io/badge/Python-3.13-2563EB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.2_LTS-172554?style=flat-square&logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.14-172554?style=flat-square&logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-2563EB?style=flat-square&logo=postgresql&logoColor=white)
![Elasticsearch](https://img.shields.io/badge/Elasticsearch-8.11-172554?style=flat-square&logo=elasticsearch&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-2563EB?style=flat-square&logo=bootstrap&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-172554?style=flat-square&logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-162_passing-FACC15?style=flat-square&labelColor=080D1A)

<br>

**[Démo en ligne](https://tournoi-snw9.onrender.com/)** · [API (Swagger)](https://tournoi-snw9.onrender.com/api/docs/)

<sub>Hébergé sur l'offre gratuite de Render : le premier chargement peut prendre ~30 s.</sub>

<br>

[Démarrage rapide](#démarrage-rapide) ·
[Fonctionnalités](#fonctionnalités) ·
[API](#api-rest) ·
[Tests](#tests) ·
[Architecture](#architecture) ·
[Choix techniques](#choix-techniques)

<br>

<img src="docs/screenshots/classement.png" alt="Classement du tournoi" width="100%">

</div>

<br>

## En bref

| | |
|---|---|
| **Fonctionnel** | Équipes (11 joueurs max), joueurs, matchs (une rencontre par paire), points 3/1/0, classement, recherche tolérante aux fautes |
| **Interface** | Templates Django + Bootstrap 5, thème sombre sur mesure, résultats de recherche en direct |
| **API** | REST complète (DRF), filtres, actions personnalisées, documentation Swagger et ReDoc |
| **Qualité** | 162 tests unitaires et d'intégration, verts sur SQLite et sur PostgreSQL + Elasticsearch |
| **Déploiement** | `docker compose up` : PostgreSQL, Elasticsearch et Django (gunicorn) en une commande |

## Aperçu

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/equipes.png" alt="Équipes et effectifs"></td>
    <td width="50%"><img src="docs/screenshots/joueurs.png" alt="Joueurs, postes et affectation"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Équipes</b> — création par formulaire Django, effectif x/11</sub></td>
    <td align="center"><sub><b>Joueurs</b> — poste et équipe en menus déroulants</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/recherche.png" alt="Recherche d'équipes et de joueurs"></td>
    <td width="50%"><img src="docs/screenshots/api-docs.png" alt="Documentation Swagger de l'API"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Recherche</b> — Elasticsearch, avec repli SQL</sub></td>
    <td align="center"><sub><b>API</b> — documentation Swagger interactive</sub></td>
  </tr>
</table>

<details>
<summary><b>Voir la page des matchs</b> (tableau de score, saisie des résultats, calendrier)</summary>
<br>
<img src="docs/screenshots/matchs.png" alt="Matchs et saisie des scores" width="100%">
</details>

## Démarrage rapide

### Avec Docker (recommandé)

```bash
cp .env.example .env          # optionnel : les valeurs par défaut fonctionnent telles quelles
docker compose up -d --build  # PostgreSQL + Elasticsearch + Django (gunicorn)
```

L'application est disponible sur **http://localhost:8000** (environ 30 s au premier démarrage, le temps qu'Elasticsearch soit prêt).

```bash
docker compose exec web python manage.py createsuperuser   # compte pour /admin/
docker compose exec web python manage.py test              # 162 tests sur PostgreSQL + Elasticsearch
docker compose logs -f web                                 # logs
docker compose down                                        # arrêt (ajouter -v pour effacer les données)
```

> [!NOTE]
> Au démarrage, le conteneur `web` attend que PostgreSQL et Elasticsearch soient prêts (healthchecks),
> applique les migrations, collecte les fichiers statiques (servis par whitenoise) et reconstruit l'index
> de recherche depuis la base. Il tourne avec un utilisateur non-root.

### En local (sans Docker)

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/macOS : source .venv/bin/activate
pip install -r django_tournoi/requirements-dev.txt

cd django_tournoi
python manage.py migrate
python manage.py runserver    # http://127.0.0.1:8000
```

Sans Docker, la base est SQLite et la recherche utilise automatiquement des requêtes SQL à la place d'Elasticsearch.
Variables d'environnement : voir [`.env.example`](.env.example) (`POSTGRES_*` active PostgreSQL,
`ELASTICSEARCH_URL` active Elasticsearch).

## Fonctionnalités

| Page | Contenu |
|---|---|
| `/equipes/` | Créer une équipe (formulaire Django) et voir les équipes avec leur effectif (x/11) |
| `/joueurs/` | Créer un joueur (menus déroulants poste et équipe) et changer l'équipe de chaque joueur |
| `/matchs/` | Créer un match, saisir ou corriger les scores, générer le calendrier complet |
| `/classement/` | Classement : J, G, N, P, buts marqués et encaissés, différence, points |
| `/recherche/` | Recherche d'équipes et de joueurs (résultats en direct, filtres Tout/Équipes/Joueurs et poste) |
| `/api/` · `/api/docs/` | API REST navigable · documentation Swagger interactive |
| `/admin/` | Administration Django (les statistiques y restent synchronisées) |

### Règles métier

- Une équipe a un `nom` (50 caractères maximum, unique) et une `ville`, et compte **11 joueurs au maximum**.
- Un joueur a un `nom` et un `poste` (Gardien, Défenseur, Milieu, Attaquant). Il peut être sans équipe.
- Un match oppose deux équipes différentes. **Chaque paire ne se rencontre qu'une fois** (A–B et B–A sont la même paire).
  Un match sans score est « à jouer ».
- Victoire 3 points, nul 1, défaite 0. Les statistiques (points, buts marqués, buts encaissés…) sont stockées sur l'équipe
  et recalculées après chaque création, modification ou suppression de match.
- Classement : points, puis différence de buts, puis buts marqués (voir [écarts](#écarts-assumés-par-rapport-au-sujet)).

## API REST

Documentation interactive complète : **http://localhost:8000/api/docs/** (Swagger) ou `/api/redoc/`.

| Méthode | Endpoint | Description |
|---|---|---|
| `GET` `POST` | `/api/equipes/` | Lister / créer des équipes · `?search=` `?ordering=nom\|ville\|points` |
| `GET` `PUT` `PATCH` `DELETE` | `/api/equipes/{id}/` | Détail d'une équipe (effectif et statistiques) |
| `GET` | `/api/equipes/{id}/joueurs/` | Action personnalisée : joueurs de l'équipe |
| `GET` `POST` | `/api/joueurs/` | Lister / créer des joueurs · `?equipe=` `?poste=` `?sans_equipe=true` `?search=` `?ordering=` |
| `GET` `PUT` `PATCH` `DELETE` | `/api/joueurs/{id}/` | Détail d'un joueur (transfert via le champ `equipe`) |
| `GET` `POST` | `/api/matchs/` | Lister / créer des matchs · `?equipe=` `?joue=true\|false` |
| `GET` `PUT` `PATCH` `DELETE` | `/api/matchs/{id}/` | Détail d'un match, saisie ou correction du score |
| `POST` | `/api/matchs/generer-calendrier/` | Action personnalisée : crée les rencontres manquantes |
| `GET` | `/api/classement/` | Classement avec rang et statistiques |
| `GET` | `/api/recherche/` | Recherche · `?q=` `?poste=` `?type=equipes\|joueurs` (Elasticsearch, repli SQL) |

Les erreurs de validation renvoient un code **400** avec un message explicite en français :

```json
{"equipe": ["L'équipe « OGC Nice » a déjà 11 joueurs (maximum atteint)."]}
{"non_field_errors": ["Ces deux équipes se sont déjà affrontées (un seul match par paire)."]}
```

## Tests

```bash
cd django_tournoi
python manage.py test                            # 162 tests (8 nécessitent Elasticsearch : ignorés hors Docker)
coverage run manage.py test && coverage report   # couverture
```

Dans Docker, les 162 tests passent sur PostgreSQL et Elasticsearch (index de test séparés, préfixés `test_`).

<details>
<summary><b>Traçabilité : chaque exigence du sujet → ses tests</b></summary>
<br>

| Exigence | Tests (`django_tournoi/tournoi/tests/`) |
|---|---|
| Équipe : `nom` ≤ 50 caractères, `ville` | `test_equipe.py` — `EquipeModelTests` |
| Vue DRF pour lister/créer des équipes | `test_equipe.py` — `EquipeApiTests` |
| Formulaire Django côté front | `test_equipe.py` — `EquipeFrontTests` |
| Joueur : `nom`, `poste` (4 choix) | `test_joueur.py` — `JoueurModelTests` |
| Menu déroulant pour le poste | `test_joueur.py` — `JoueurFrontTests` |
| ForeignKey Joueur → Équipe | `test_assignation.py` — `RelationTests` |
| Limite de 11 joueurs (validée dans le modèle `Equipe`) | `test_assignation.py` — `LimiteJoueursModelTests` (+ API et formulaire) |
| Menu déroulant d'équipe pour chaque joueur | `test_assignation.py` — `AssignationFrontTests` |
| Routages correctement configurés | `test_configuration.py` — `RoutingTests` |
| Serializers correctement configurés | `test_configuration.py` — `SerializerConfigurationTests` |
| Joueur relié à l'équipe et testé dans l'API | `test_integration.py` — `JoueurEquipeApiTests` |
| La limite de joueurs fonctionne (scénario complet) | `test_integration.py` — `LimiteScenarioTests` |
| Match : deux équipes et leurs buts | `test_match.py` — `MatchModelTests` |
| Points 3 / 1 / 0, buts marqués / encaissés stockés | `test_match.py` — `PointsTests`, `StatsTests`, `MatchApiTests` |
| Chaque équipe affronte les autres de façon unique | `test_match.py` — `MatchModelTests` (validation + contrainte en base), `CalendrierTests` |
| Classement trié par points, puis départage | `test_classement.py` — `ClassementServiceTests` |
| Scores correctement calculés et affichés | `test_match.py` — `MatchFrontTests`, `test_classement.py` — `ClassementPageTests` |
| Statistiques synchronisées depuis l'administration | `test_admin.py` |
| Bonus : recherche par noms et postes (Elasticsearch + API DRF) | `test_recherche.py` |
| Bonus : documentation de l'API, filtres | `test_api_docs_filtres.py` |

</details>

## Architecture

```
.
├── docker-compose.yml          # db (PostgreSQL) + elasticsearch + web
├── .env.example
├── docs/screenshots/           # captures du README
└── django_tournoi/
    ├── Dockerfile, docker-entrypoint.sh
    ├── requirements.txt, requirements-dev.txt
    ├── config/                 # settings (variables d'environnement), urls
    └── tournoi/
        ├── models.py           # Equipe, Joueur, Match + règles et contraintes
        ├── services.py         # points, statistiques, calendrier, classement
        ├── search.py           # recherche Elasticsearch + repli SQL
        ├── documents.py        # index Elasticsearch (django-elasticsearch-dsl)
        ├── serializers.py      # API : sérialisation et validation
        ├── views.py            # ViewSets DRF + vues front
        ├── forms.py            # formulaires Django (Bootstrap)
        ├── admin.py
        ├── static/tournoi/css/theme.css   # thème sur mesure (variables CSS Bootstrap)
        ├── templates/tournoi/  # pages Bootstrap 5
        └── tests/              # un fichier par étape du sujet
```

## Choix techniques

- **Règles métier dans le modèle, jamais dupliquées.** La limite de 11 joueurs est définie une seule fois
  (`Equipe.valider_effectif`) et appliquée par le formulaire, le serializer et `Joueur.save()`. Un verrou
  de ligne (`select_for_update`) empêche deux ajouts simultanés de dépasser la limite.
- **Une seule rencontre par paire, garantie par la base.** Contrainte d'unicité sur `(Least, Greatest)` des
  deux équipes, valable sur SQLite comme sur PostgreSQL ; Django la vérifie aussi lors de la validation.
- **Statistiques stockées, recalculées entièrement.** Le calcul des points (`services.points_match`) et la mise
  à jour des statistiques (`services.mettre_a_jour_stats`) sont appelés depuis les serializers et les vues
  (API, front, admin). Recalculer à partir des matchs, plutôt qu'ajouter ou retirer des points, garde des
  valeurs justes après une correction de score ou un changement d'équipe.
- **Recherche résiliente.** La base de données reste la source de vérité. Elasticsearch est synchronisé à chaque
  écriture (joueurs ré-indexés si leur équipe change) et tolère accents, fautes de frappe et saisie partielle.
  S'il est indisponible, la recherche bascule sur SQL (`"moteur": "base de données"`) et les écritures
  n'échouent pas. Reconstruction de l'index : `python manage.py search_index --rebuild -f`.
- **Thème sans étape de build.** Un seul fichier CSS surcharge les variables de Bootstrap 5.3 (mode sombre),
  avec des contrastes conformes WCAG AA ; aucun framework JS, comme demandé par le sujet.
- **Performances.** L'effectif des équipes et le classement sont calculés en une requête SQL (`annotate`), sans N+1.
- **Configuration par variables d'environnement**, prête pour Docker : SQLite par défaut, PostgreSQL si `POSTGRES_DB`
  est défini, Elasticsearch si `ELASTICSEARCH_URL` est défini.
- **Démarche.** Tests écrits avant le code pour chaque règle, un commit par étape du sujet (voir l'historique git).

## Écarts assumés par rapport au sujet

> [!IMPORTANT]
> **Départage du classement.** Le sujet demande « points, puis buts marqués ». La **différence de buts** a été ajoutée
> comme premier critère de départage, comme dans la plupart des championnats :
> points → différence de buts → buts marqués → nom (ordre stable). Pour revenir strictement au sujet, il suffit
> de retirer `-diff_buts` dans `services.classement()`.

> [!NOTE]
> **Django 4.2.30 au lieu de 4.2.6.** Même version majeure (Django 4, LTS), avec les correctifs de sécurité
> et la compatibilité Python 3.13.
