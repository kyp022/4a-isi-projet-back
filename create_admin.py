"""Script CLI pour créer un compte administrateur.

Usage :
    python create_admin.py <username> <password>
"""

import argparse
import sys

from auth import create_user, find_user_by_username


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Créer un compte administrateur Pol-eat-heck (CLI uniquement)."
    )
    parser.add_argument("username", help="Nom d'utilisateur de l'administrateur")
    parser.add_argument("password", help="Mot de passe de l'administrateur")
    args = parser.parse_args()

    if len(args.username) < 3:
        print("Erreur : le nom d'utilisateur doit contenir au moins 3 caractères.", file=sys.stderr)
        sys.exit(1)

    if len(args.password) < 4:
        print("Erreur : le mot de passe doit contenir au moins 4 caractères.", file=sys.stderr)
        sys.exit(1)

    if find_user_by_username(args.username) is not None:
        print(f"Erreur : l'utilisateur '{args.username}' existe déjà.", file=sys.stderr)
        sys.exit(1)

    admin = create_user(username=args.username, password=args.password, role="admin")
    print(f"Compte administrateur '{admin['username']}' créé avec succès (id={admin['id']}).")


if __name__ == "__main__":
    main()
