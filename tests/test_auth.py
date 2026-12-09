"""
Authentication tests: registration, login, and token verification.
"""


class TestRegistration:
    def test_register_successfully(self, client):
        resp = client.post("/auth/register", json={
            "email": "new@example.com",
            "full_name": "New User",
            "password": "password123",
            "role": "employee",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "new@example.com"
        assert data["role"] == "employee"
        assert "hashed_password" not in data  # must never leak

    def test_register_ignores_submitted_admin_role(self, client):
        resp = client.post("/auth/register", json={
            "email": "new@example.com",
            "full_name": "New User",
            "password": "password123",
            "role": "admin",
        })
        assert resp.status_code == 201
        assert resp.json()["role"] == "employee"

    def test_register_duplicate_email(self, client):
        payload = {
            "email": "dup@example.com",
            "full_name": "User",
            "password": "password123",
            "role": "employee",
        }
        client.post("/auth/register", json=payload)
        resp = client.post("/auth/register", json=payload)
        assert resp.status_code == 409

    def test_register_invalid_email(self, client):
        resp = client.post("/auth/register", json={
            "email": "not-an-email",
            "full_name": "User",
            "password": "password123",
            "role": "employee",
        })
        assert resp.status_code == 422

    def test_register_short_password(self, client):
        resp = client.post("/auth/register", json={
            "email": "user@example.com",
            "full_name": "User",
            "password": "short",
            "role": "employee",
        })
        assert resp.status_code == 422

    def test_register_missing_fields(self, client):
        resp = client.post("/auth/register", json={
            "email": "user@example.com",
        })
        assert resp.status_code == 422


class TestLogin:
    def test_login_successfully(self, client):
        client.post("/auth/register", json={
            "email": "login@example.com",
            "full_name": "Login User",
            "password": "password123",
            "role": "employee",
        })
        resp = client.post("/auth/login", data={
            "username": "login@example.com",
            "password": "password123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client):
        client.post("/auth/register", json={
            "email": "user@example.com",
            "full_name": "User",
            "password": "password123",
            "role": "employee",
        })
        resp = client.post("/auth/login", data={
            "username": "user@example.com",
            "password": "wrongpassword",
        })
        assert resp.status_code == 401

    def test_login_nonexistent_email(self, client):
        resp = client.post("/auth/login", data={
            "username": "ghost@example.com",
            "password": "password123",
        })
        assert resp.status_code == 401


class TestProtectedRoutes:
    def test_access_with_valid_token(self, admin_client):
        resp = admin_client.get("/auth/me")
        assert resp.status_code == 200
        assert resp.json()["email"] == "admin@test.com"

    def test_access_with_invalid_token(self, client):
        client.headers.update({"Authorization": "Bearer fake.token.here"})
        resp = client.get("/auth/me")
        assert resp.status_code == 401

    def test_access_with_no_token(self, client):
        resp = client.get("/auth/me")
        assert resp.status_code == 401
