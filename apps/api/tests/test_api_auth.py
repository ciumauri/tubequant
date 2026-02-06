"""Testes das rotas de autenticação: register, login, me."""
import pytest
from fastapi import status


def test_register_ok(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "novo@example.com", "password": "senha123"},
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["email"] == "novo@example.com"
    assert data["role"] == "USER"
    assert "id" in data


def test_register_email_duplicado(client):
    client.post(
        "/api/auth/register",
        json={"email": "dup@example.com", "password": "senha123"},
    )
    response = client.post(
        "/api/auth/register",
        json={"email": "dup@example.com", "password": "outrasenha"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "já cadastrado" in response.json()["detail"].lower()


def test_register_senha_curta(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "a@b.com", "password": "12345"},
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_login_ok(client, db_session):
    from app.core.auth import get_password_hash
    from app.models.user import User, UserRole

    user = User(
        email="login@example.com",
        password_hash=get_password_hash("minhasenha"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()

    response = client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "minhasenha"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "login@example.com"


def test_login_email_inexistente(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "naoexiste@example.com", "password": "qualquer"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert "incorretos" in response.json()["detail"].lower()


def test_login_senha_errada(client, db_session):
    from app.core.auth import get_password_hash
    from app.models.user import User, UserRole

    user = User(
        email="user@example.com",
        password_hash=get_password_hash("correta"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()

    response = client.post(
        "/api/auth/login",
        json={"email": "user@example.com", "password": "errada"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_me_sem_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_me_com_token(client, auth_headers):
    response = client.get("/api/auth/me", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["email"] == "teste@example.com"
    assert data["role"] == "USER"
    assert "id" in data


def test_me_token_invalido(client):
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer token-invalido"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
