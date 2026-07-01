def test_register_student(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.student@test.com",
            "password": "password123",
            "full_name": "New Student",
            "role": "student",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "new.student@test.com"
    assert body["role"] == "student"
    assert "hashed_password" not in body


def test_register_supervisor(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.supervisor@test.com",
            "password": "password123",
            "full_name": "New Supervisor",
            "role": "supervisor",
        },
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "supervisor"


def test_register_cannot_self_assign_admin(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "wannabe.admin@test.com",
            "password": "password123",
            "full_name": "Wannabe Admin",
            "role": "admin",
        },
    )
    # "admin" isn't a valid value for the public registration role field.
    assert resp.status_code == 422


def test_register_duplicate_email_conflict(client):
    payload = {
        "email": "dupe@test.com",
        "password": "password123",
        "full_name": "Dupe",
        "role": "student",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201
    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


def test_login_success_and_use_token(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "login@test.com",
            "password": "password123",
            "full_name": "Login Test",
            "role": "student",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": "login@test.com", "password": "password123"},
    )
    assert resp.status_code == 200
    tokens = resp.json()
    assert "access_token" in tokens and "refresh_token" in tokens

    me = client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == "login@test.com"


def test_login_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "wrongpw@test.com",
            "password": "password123",
            "full_name": "Wrong PW",
            "role": "student",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": "wrongpw@test.com", "password": "not-the-password"},
    )
    assert resp.status_code == 401


def test_login_unknown_email(client):
    resp = client.post(
        "/api/v1/auth/login",
        data={"username": "nobody@test.com", "password": "whatever123"},
    )
    assert resp.status_code == 401


def test_refresh_token_flow(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "refresh@test.com",
            "password": "password123",
            "full_name": "Refresh Test",
            "role": "student",
        },
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        data={"username": "refresh@test.com", "password": "password123"},
    )
    refresh_token = login_resp.json()["refresh_token"]

    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_refresh_rejects_access_token(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "refresh2@test.com",
            "password": "password123",
            "full_name": "Refresh Test 2",
            "role": "student",
        },
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        data={"username": "refresh2@test.com", "password": "password123"},
    )
    access_token = login_resp.json()["access_token"]

    # Using an access token where a refresh token is expected must fail.
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})
    assert resp.status_code == 401


def test_protected_endpoint_requires_token(client):
    resp = client.get("/api/v1/users/me")
    assert resp.status_code == 401


def test_protected_endpoint_rejects_garbage_token(client):
    resp = client.get("/api/v1/users/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401
