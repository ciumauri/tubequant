"""Testes do AuthService: registro e autenticação."""
import pytest
from fastapi import HTTPException

from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserLogin
from app.services.auth_service import AuthService


def test_register_user_ok(db_session):
    service = AuthService(db_session)
    user_data = UserCreate(email="svc@example.com", password="senha123")
    user = service.register_user(user_data)
    assert user.email == "svc@example.com"
    assert user.role == UserRole.USER
    assert user.password_hash is not None
    assert user.id is not None


def test_register_user_email_duplicado_raise(db_session):
    service = AuthService(db_session)
    user_data = UserCreate(email="dup2@example.com", password="senha123")
    service.register_user(user_data)
    with pytest.raises(HTTPException) as exc_info:
        service.register_user(user_data)
    assert exc_info.value.status_code == 400
    assert "já cadastrado" in exc_info.value.detail.lower()


def test_authenticate_user_ok(db_session):
    service = AuthService(db_session)
    user_data = UserCreate(email="auth@example.com", password="minhasenha")
    created = service.register_user(user_data)
    result = service.authenticate_user(UserLogin(email="auth@example.com", password="minhasenha"))
    assert "access_token" in result
    assert result["user"]["email"] == "auth@example.com"
    assert result["user"]["id"] == str(created.id)


def test_authenticate_user_email_inexistente_raise(db_session):
    service = AuthService(db_session)
    with pytest.raises(HTTPException) as exc_info:
        service.authenticate_user(UserLogin(email="nao@example.com", password="x"))
    assert exc_info.value.status_code == 401


def test_authenticate_user_senha_errada_raise(db_session):
    service = AuthService(db_session)
    service.register_user(UserCreate(email="pwd@example.com", password="correta"))
    with pytest.raises(HTTPException) as exc_info:
        service.authenticate_user(UserLogin(email="pwd@example.com", password="errada"))
    assert exc_info.value.status_code == 401


def test_get_user_by_id_ok(db_session):
    service = AuthService(db_session)
    created = service.register_user(UserCreate(email="get@example.com", password="x12345"))
    user = service.get_user_by_id(created.id)
    assert user is not None
    assert user.id == created.id
    assert user.email == "get@example.com"


def test_get_user_by_id_inexistente(db_session):
    import uuid

    service = AuthService(db_session)
    user = service.get_user_by_id(uuid.uuid4())
    assert user is None
