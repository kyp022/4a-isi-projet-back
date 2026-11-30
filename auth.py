from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import string
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


bearer_scheme = HTTPBearer()


USERS_FILE = Path(__file__).parent / "users.json"


users_db: list[dict] = []
sessions_db: dict[str, int] = {}  # token -> user_id
_next_user_id: int = 1
_last_loaded_mtime: float = 0.0


def load_users() -> None:
    """Charge les utilisateurs depuis users.json s'il a été créé ou modifié."""
    global users_db, _next_user_id, _last_loaded_mtime
    if not USERS_FILE.exists():
        return
    mtime = USERS_FILE.stat().st_mtime
    if mtime <= _last_loaded_mtime:
        return
    users_db = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    _next_user_id = max((u["id"] for u in users_db), default=0) + 1
    _last_loaded_mtime = mtime


def save_users() -> None:
    """Sauvegarde les utilisateurs dans users.json (avec mots de passe hachés uniquement)."""
    global _last_loaded_mtime
    USERS_FILE.write_text(json.dumps(users_db, indent=2, ensure_ascii=False), encoding="utf-8")
    _last_loaded_mtime = USERS_FILE.stat().st_mtime


load_users()


def generate_random_password(length: int = 12) -> str:
    """Génère un mot de passe aléatoire cryptographiquement sûr."""
    alphabet = string.ascii_letters + string.digits + "!@#$%&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def hash_password(password: str) -> str:
    """Hache un mot de passe avec un sel aléatoire (PBKDF2-SHA256)."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Vérifie qu'un mot de passe correspond au hash stocké."""
    salt, expected_hex = stored_hash.split("$", 1)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return hmac.compare_digest(digest.hex(), expected_hex)


def find_user_by_username(username: str) -> Optional[dict]:
    load_users()
    for user in users_db:
        if user["username"] == username:
            return user
    return None


def find_user_by_id(user_id: int) -> Optional[dict]:
    load_users()
    for user in users_db:
        if user["id"] == user_id:
            return user
    return None


def get_all_users() -> list[dict]:
    load_users()
    return users_db


def create_user(username: str, password: str, role: str = "user") -> dict:
    """Crée un utilisateur avec son mot de passe haché et le persiste dans users.json."""
    global _next_user_id
    load_users()
    user = {
        "id": _next_user_id,
        "username": username,
        "password_hash": hash_password(password),
        "role": role,
        "is_blocked": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _next_user_id += 1
    users_db.append(user)
    save_users()
    return user


def create_session_token(user_id: int) -> str:
    """Crée un token aléatoire associé à l'utilisateur connecté."""
    token = secrets.token_urlsafe(32)
    sessions_db[token] = user_id
    return token



def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Récupère l'utilisateur connecté à partir du token Bearer."""
    user_id = sessions_db.get(credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
        )
    user = find_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur introuvable",
        )
    return user


def require_active_user(current_user: dict = Depends(get_current_user)) -> dict:
    """Vérifie que l'utilisateur connecté n'est pas bloqué."""
    if current_user["is_blocked"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Compte bloqué par un administrateur",
        )
    return current_user


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Vérifie que l'utilisateur connecté a le rôle administrateur."""
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs",
        )
    return current_user
