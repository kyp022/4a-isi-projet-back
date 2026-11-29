# Pol-eat-heck — Back-end (`4a-isi-projet-back`)

Application Web de gestion de menus permanents à la semaine et de réservation de produits/menus à l'avance. Ce dépôt contient l'API Back-end développée en **Python** avec **FastAPI**.

## Équipe & Collaborateurs
- **Ryan SID** (`@kyp022`) — Back-end (API FastAPI)
- **Mohammed-Nadir** (`@zakii218`) — Back-end/Front-end
- **Ralph YOUNES** (`@RalphYounes`) — Base de données (SQLite)
- **Zyad M'HANNIHA** (`@AKaz23`) — Front-end (HTML/CSS/JS)
- **Enseignant :** `esirem-chassel`

## Liens vers les autres dépôts du projet
- **Base de données (SQLite) :** https://github.com/RalphYounes/4a-isi-projet-db
- **Back-end (FastAPI) :** https://github.com/kyp022/4a-isi-projet-back
- **Front-end (HTML/CSS/JS) :** https://github.com/AKaz23/4a-isi-projet-front-akaz

## Structure actuelle du dépôt
- `main.py` : point d'entrée FastAPI, CORS et routes `/api/...`
- `schemas.py` : modèles Pydantic de validation des requêtes et réponses
- `auth.py` : génération/hachage des mots de passe, tokens Bearer et dépendances de rôles (`get_current_user`, `require_active_user`, `require_admin`)
- `store.py` : stockage temporaire en mémoire (aligné sur le schéma SQLite de Ralph) et fonctions métier
- `pyproject.toml` : point d'entrée FastAPI (`main:app`)
- `requirements.txt` : dépendances Python (`fastapi[standard]`)
