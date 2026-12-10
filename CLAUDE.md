# CLAUDE.md — Scanlitt technical test

Context for AI assistants working on this repository.

## Project
Internship technical test for Scanlitt. Monorepo:
- `django_tournoi/` — **Dev test**: football tournament web app (Django 4.2 LTS + DRF 3.14, Bootstrap 5).
- `data/` — **Data test** (later): analysis + ML prediction on Kaggle "International Football Results".

The brief is strict ("lisez bien les consignes"): every requirement of the brief must be
covered explicitly and traceably (model, form, API, test). Do not drop or rename required items.

## Domain rules (Dev test)
- `Equipe`: `nom` (max 50 chars), `ville`. Max **11 players** per team — validated in the `Equipe` model.
- `Joueur`: `nom`, `poste` in {Gardien, Défenseur, Milieu, Attaquant}, `ForeignKey` to `Equipe`.
- `Match`: two different teams + goals for each. **One match per pair** (A–B == B–A), enforced
  in validation and at DB level.
- Points: win 3, draw 1, loss 0. Stats (`points`, `buts_marques`, `buts_encaisses`) are **stored**
  on `Equipe` and recomputed whenever a match is created/updated/deleted.
- Ranking: points desc, then goal difference desc, then goals scored desc, then name
  (deliberate deviation from the brief, which only says points then goals scored; documented in README).

## Conventions
- Domain models/fields in **French** (as in the brief); technical code, comments, commit messages in **English**;
  README and UI in **French**.
- Business rules live in the model layer (`clean()` + DB constraints); serializers and forms call them,
  never duplicate them.
- Tests first for each business rule; one commit per brief step, clear messages.
- Settings via environment variables: SQLite by default, PostgreSQL when `POSTGRES_DB` is set,
  Elasticsearch when `ELASTICSEARCH_URL` is set (search falls back to SQL otherwise; tests use `test_` indices).

## Commands (run from `django_tournoi/`, Windows venv at repo root)
```bash
../.venv/Scripts/python manage.py runserver
../.venv/Scripts/python manage.py makemigrations && ../.venv/Scripts/python manage.py migrate
../.venv/Scripts/python manage.py test
# Full stack (PostgreSQL + Elasticsearch), from repo root:
docker compose up -d --build && docker compose exec web python manage.py test
```
