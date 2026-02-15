"""
Cria ou atualiza o usuário admin (role ADMIN).
Uso (na raiz do repo ou em apps/api):
  PYTHONPATH=apps/api python -m app.scripts.create_admin_user
  ou: cd apps/api && python -m app.scripts.create_admin_user

Variáveis de ambiente: DATABASE_URL (ou .env).
"""
import os
import sys

# Permitir importar app (rodando de apps/api ou da raiz do repo)
_APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _APP_ROOT not in sys.path:
    sys.path.insert(0, _APP_ROOT)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.auth import get_password_hash
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository

ADMIN_EMAIL = "admin@tubequant.com"
ADMIN_PASSWORD = "Open02110627$*"


def main():
    print("Criando/atualizando usuário admin...")
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        repo = UserRepository(db)
        user = repo.get_by_email(ADMIN_EMAIL)
        password_hash = get_password_hash(ADMIN_PASSWORD)
        if user:
            user.password_hash = password_hash
            user.role = UserRole.ADMIN
            repo.update(user)
            print(f"Usuário {ADMIN_EMAIL} atualizado para role ADMIN.")
        else:
            user = User(
                email=ADMIN_EMAIL,
                password_hash=password_hash,
                role=UserRole.ADMIN,
            )
            repo.create(user)
            print(f"Usuário admin criado: {ADMIN_EMAIL}")
        print("Pronto. Faça login no front com esse email e senha.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
