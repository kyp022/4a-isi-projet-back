import hashlib
import hmac
import secrets
import string
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import SQLModel, Session, select

from db.database import engine
from db.models import User


bearer_scheme = HTTPBearer()

sessions_db: dict[str, int] = {}

SQLModel.metadata.create_all(engine)


def _user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "password_hash": user.password_hash,
        "role": user.role,
        "is_blocked": user.is_blocked,
        "created_at": user.created_at.isoformat(),
    }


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
    with Session(engine) as session:
        user = session.exec(select(User).where(User.username == username)).first()
        return _user_to_dict(user) if user else None


def find_user_by_id(user_id: int) -> Optional[dict]:
    with Session(engine) as session:
        user = session.get(User, user_id)
        return _user_to_dict(user) if user else None


def get_all_users() -> list[dict]:
    with Session(engine) as session:
        users = session.exec(select(User)).all()
        return [_user_to_dict(u) for u in users]


def create_user(username: str, password: str, role: str = "user") -> dict:
    """Crée un utilisateur dans la table SQLite users avec mot de passe haché."""
    with Session(engine) as session:
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            is_blocked=False,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return _user_to_dict(user)


def update_user_password(user_id: int, new_password: str) -> None:
    with Session(engine) as session:
        user = session.get(User, user_id)
        if user is not None:
            user.password_hash = hash_password(new_password)
            session.add(user)
            session.commit()


def set_user_blocked(user_id: int, is_blocked: bool) -> Optional[dict]:
    with Session(engine) as session:
        user = session.get(User, user_id)
        if user is None:
            return None
        user.is_blocked = is_blocked
        session.add(user)
        session.commit()
        session.refresh(user)
        return _user_to_dict(user)


def create_session_token(user_id: int) -> str:
    """Crée un token aléatoire associé à l'utilisateur connecté."""
    token = secrets.token_urlsafe(32)
    sessions_db[token] = user_id
    return token


# --- Dépendances FastAPI (Depends) ---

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
