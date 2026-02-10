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


def test_export_me_sem_token(client):
    response = client.get("/api/auth/me/export")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_export_me_com_token(client, auth_headers):
    response = client.get("/api/auth/me/export", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "user" in data
    assert "channels" in data
    assert "exported_at" in data
    assert data["user"]["email"] == "teste@example.com"


def test_change_password_ok(client, db_session):
    """PATCH /api/auth/me/password altera a senha com sucesso."""
    from app.core.auth import get_password_hash
    from app.models.user import User, UserRole

    user = User(
        email="changepw@example.com",
        password_hash=get_password_hash("oldpass"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()

    login_resp = client.post("/api/auth/login", json={"email": "changepw@example.com", "password": "oldpass"})
    assert login_resp.status_code == status.HTTP_200_OK
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.patch(
        "/api/auth/me/password",
        headers=headers,
        json={"current_password": "oldpass", "new_password": "newpass"},
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT

    assert client.post("/api/auth/login", json={"email": "changepw@example.com", "password": "oldpass"}).status_code == status.HTTP_401_UNAUTHORIZED
    assert client.post("/api/auth/login", json={"email": "changepw@example.com", "password": "newpass"}).status_code == status.HTTP_200_OK


def test_change_password_wrong_current(client, auth_headers):
    """PATCH /api/auth/me/password com senha atual errada retorna 400."""
    response = client.patch(
        "/api/auth/me/password",
        headers=auth_headers,
        json={"current_password": "senha_errada", "new_password": "nova_senha"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "senha" in response.json().get("detail", "").lower() or "incorreta" in response.json().get("detail", "").lower()


def test_delete_me_sem_token(client):
    response = client.request(
        "DELETE", "/api/auth/me", json={"confirm": True}
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_delete_me_sem_confirm(client, auth_headers):
    response = client.request(
        "DELETE", "/api/auth/me",
        headers=auth_headers,
        json={"confirm": False},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "confirmação" in response.json()["detail"].lower()


def test_delete_me_ok(client, db_session, auth_headers):
    """Exclui conta; após isso o usuário não consegue mais fazer login."""
    from app.core.auth import get_password_hash
    from app.models.user import User, UserRole

    user = User(
        email="delete@example.com",
        password_hash=get_password_hash("minhasenha"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "delete@example.com", "password": "minhasenha"},
    )
    assert login_resp.status_code == status.HTTP_200_OK
    token = login_resp.json()["access_token"]

    del_resp = client.request(
        "DELETE", "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"confirm": True, "password": "minhasenha"},
    )
    assert del_resp.status_code == status.HTTP_204_NO_CONTENT

    login_again = client.post(
        "/api/auth/login",
        json={"email": "delete@example.com", "password": "minhasenha"},
    )
    assert login_again.status_code == status.HTTP_401_UNAUTHORIZED
