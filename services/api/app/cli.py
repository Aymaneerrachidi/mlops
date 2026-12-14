import getpass

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .db import SessionLocal
from .models import Role, User, UserRole
from .security import password_hash


def main():
    email = input("Adresse administrateur : ").strip().lower()
    name = input("Nom complet : ").strip()
    password = getpass.getpass("Mot de passe (12 caractères minimum) : ")
    if not email or len(name) < 2 or len(password) < 12:
        raise SystemExit("Saisie invalide")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            raise SystemExit("Compte déjà présent")
        user = User(email=email, full_name=name, password_hash=password_hash.hash(password))
        user.roles = [UserRole(role=Role.admin)]
        db.add(user)
        db.commit()
    print("Administrateur créé")


if __name__ == "__main__":
    main()
