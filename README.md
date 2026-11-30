# Pol-eat-heck — Back-end (`4a-isi-projet-back`)

Application Web de gestion de menus permanents à la semaine et de réservation de produits/menus à l'avance. Ce dépôt contient l'API Back-end développée en **Python** avec **FastAPI**.

## Équipe & Collaborateurs
- **Ryan SID** (`@kyp022`) — Back-end (API FastAPI & CLI Admin)
- **Ralph YOUNES** (`@RalphYounes`) — Base de données (SQLite)
- **Zyad M'HANNIHA** (`@AKaz23`) — Front-end (HTML/CSS/JS)
- **Mohammed-Nadir** (`@zakii218`) — Front-end (HTML/CSS/JS)
- **Enseignant :** `esirem-chassel`

## Liens vers les autres dépôts du projet
- **Base de données (SQLite) :** https://github.com/RalphYounes/4a-isi-projet-db
- **Back-end (FastAPI) :** https://github.com/kyp022/4a-isi-projet-back
- **Front-end (HTML/CSS/JS) :** https://github.com/AKaz23/4a-isi-projet-front-akaz

---

## Installation & Lancement

```bash
# 1. Cloner le dépôt
git clone https://github.com/kyp022/4a-isi-projet-back
cd 4a-isi-projet-back

# 2. Créer et activer l'environnement virtuel
py -m venv .venv
# Git Bash / Linux :
source .venv/Scripts/activate
# PowerShell :
# .\.venv\Scripts\Activate.ps1

# 3. Installer les dépendances (FastAPI + SQLModel)
pip install -r requirements.txt

# 4. Configurer la base SQLite (.env)
cp .env.example .env

# 5. (Optionnel) Créer un compte administrateur en CLI uniquement
python create_admin.py admin monMotDePasse

# 6. Lancer le serveur FastAPI en mode développement (crée les tables SQLite automatiquement)
fastapi dev
```

- L'API est accessible sur `http://127.0.0.1:8000/api/`
- La documentation interactive Swagger est accessible sur `http://127.0.0.1:8000/docs`

---

## Structure du dépôt

| Fichier | Rôle |
|---|---|
| `main.py` | Application FastAPI, configuration CORS et toutes les routes `/api/...` |
| `schemas.py` | Modèles Pydantic (`BaseModel`) de validation des requêtes et réponses JSON |
| `auth.py` | Génération/hachage des mots de passe (`PBKDF2-SHA256`), tokens Bearer, accès table `users` SQLite et dépendances FastAPI (`get_current_user`, `require_active_user`, `require_admin`) |
| `store.py` | Couche d'accès SQLModel / SQLite (produits, menus, fermetures, réservations) + traduction des statuts/jours entre BDD et Front |
| `db/` | Modèles SQLModel (`models.py`) et moteur SQLite (`database.py`) issus du dépôt `4a-isi-projet-db` de Ralph |
| `create_admin.py` | Script CLI permettant de créer un compte administrateur hors HTTP |
| `pyproject.toml` | Déclaration du point d'entrée FastAPI (`main:app`) |
| `requirements.txt` | Dépendances Python (`fastapi[standard]`, `sqlmodel`) |

---

## Routes API

Les routes protégées attendent le header HTTP `Authorization: Bearer <token>` (token renvoyé par `POST /api/login`).  
Les statuts de réservation utilisés sont : `en_attente`, `recuperee`, `annulee`, `non_honoree`.

| Méthode | Route | Accès | Description |
|---|---|---|---|
| `GET` | `/api/` | Public | Version de l'API |
| `POST` | `/api/register` | Public | Créer un compte (renvoie un mot de passe aléatoire une seule fois) |
| `POST` | `/api/login` | Public | Connexion (`username` + `password`) et obtention du token Bearer |
| `PATCH` | `/api/users/password` | Utilisateur connecté | Modifier son mot de passe |
| `GET` | `/api/admin/users` | Admin | Lister les utilisateurs (id, username, role, is_blocked) |
| `PATCH` | `/api/admin/users/{uid}/block` | Admin | Bloquer ou débloquer un compte utilisateur |
| `GET` | `/api/products` | Public | Lister les produits (prix en centimes `price_cents`, stock) |
| `POST` | `/api/admin/products` | Admin | Créer un produit |
| `PATCH` | `/api/admin/products/{pid}` | Admin | Modifier un produit, son stock ou sa disponibilité |
| `DELETE` | `/api/admin/products/{pid}` | Admin | Désactiver un produit (*soft-delete* `is_active = false`) |
| `GET` | `/api/menus` | Public | Lister les menus avec leurs produits et disponibilités |
| `POST` | `/api/admin/menus` | Admin | Créer un menu et ses disponibilités (`weekday` ou `start_date`/`end_date`) |
| `DELETE` | `/api/admin/menus/{mid}` | Admin | Désactiver un menu (*soft-delete* `is_active = false`) |
| `GET` | `/api/closures` | Public | Lister les jours de fermeture |
| `POST` | `/api/admin/closures` | Admin | Ajouter un jour de fermeture |
| `DELETE` | `/api/admin/closures/{closed_date}` | Admin | Supprimer un jour de fermeture |
| `POST` | `/api/reservations` | Utilisateur non bloqué | Passer une réservation à l'avance |
| `GET` | `/api/reservations` | Utilisateur connecté | Consulter ses propres réservations |
| `GET` | `/api/admin/reservations` | Admin | Lister toutes les réservations avec le `username` |
| `PATCH` | `/api/admin/reservations/{rid}/status` | Admin | Mettre à jour le statut d'une réservation |

---

## Conception

### Conception globale (flux entre les 3 parties)

```mermaid
flowchart LR
    Front["Front-end (HTML/CSS/JS)<br/>4a-isi-projet-front-akaz"]
    Back["Back-end (API FastAPI)<br/>4a-isi-projet-back"]
    DB[("Base de données (SQLite)<br/>4a-isi-projet-db")]
    CLI["CLI Admin<br/>create_admin.py"]

    Front -->|"Requêtes HTTP / JSON (fetch)<br/>+ Authorization: Bearer"| Back
    Back -->|"Réponses JSON / codes HTTP"| Front
    Back <-->|"Requêtes SQLModel / SQL"| DB
    CLI -->|"Création compte admin<br/>(hors HTTP)"| DB
```

### Conception Back-end — Authentification & Réservation

```mermaid
sequenceDiagram
    actor User as Utilisateur (Front)
    participant API as FastAPI (main.py)
    participant Auth as auth.py (Depends)
    participant Store as store.py / DB

    User->>API: POST /api/register {username}
    API->>Auth: generate_random_password() + hash_password()
    API-->>User: 201 Created {generated_password} (une seule fois)

    User->>API: POST /api/login {username, password}
    API->>Auth: verify_password() + create_session_token()
    API-->>User: 200 OK {id, username, role, is_blocked, token}

    User->>API: POST /api/reservations (Bearer token + pickup_date + items)
    API->>Auth: require_active_user (401 si invalide, 403 si bloqué)
    API->>Store: Vérif jour de fermeture (400 si fermé)
    API->>Store: Vérif dispo produits/menus + calcul stock cumulé (400/404/409)
    API->>Store: Décrémentation stock + enregistrement (status="en_attente")
    API-->>User: 201 Created {reservation}
```
