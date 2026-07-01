def test_read_own_profile(client, student_headers, student_user):
    resp = client.get("/api/v1/users/me", headers=student_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == student_user.id


def test_update_own_profile(client, student_headers):
    resp = client.patch(
        "/api/v1/users/me", json={"full_name": "Updated Name"}, headers=student_headers
    )
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Updated Name"


def test_student_cannot_update_own_role(client, student_headers):
    # UserSelfUpdate has no `role` field, so it's simply ignored, not applied.
    resp = client.patch("/api/v1/users/me", json={"role": "admin"}, headers=student_headers)
    assert resp.status_code == 200
    assert resp.json()["role"] == "student"


def test_non_admin_cannot_list_users(client, student_headers, supervisor_headers):
    resp = client.get("/api/v1/users", headers=student_headers)
    assert resp.status_code == 403
    resp = client.get("/api/v1/users", headers=supervisor_headers)
    assert resp.status_code == 403


def test_admin_can_list_users(client, admin_headers, student_user, supervisor_user):
    resp = client.get("/api/v1/users", headers=admin_headers)
    assert resp.status_code == 200
    emails = {u["email"] for u in resp.json()}
    assert student_user.email in emails
    assert supervisor_user.email in emails


def test_admin_can_filter_users_by_role(client, admin_headers, student_user, supervisor_user):
    resp = client.get("/api/v1/users?role=student", headers=admin_headers)
    assert resp.status_code == 200
    roles = {u["role"] for u in resp.json()}
    assert roles == {"student"}


def test_admin_can_create_admin_user(client, admin_headers):
    resp = client.post(
        "/api/v1/users",
        json={
            "email": "second.admin@test.com",
            "password": "password123",
            "full_name": "Second Admin",
            "role": "admin",
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "admin"


def test_non_admin_cannot_create_user(client, student_headers):
    resp = client.post(
        "/api/v1/users",
        json={
            "email": "sneaky@test.com",
            "password": "password123",
            "full_name": "Sneaky",
            "role": "admin",
        },
        headers=student_headers,
    )
    assert resp.status_code == 403


def test_admin_can_update_and_deactivate_user(client, admin_headers, student_user):
    resp = client.patch(
        f"/api/v1/users/{student_user.id}",
        json={"is_active": False, "role": "supervisor"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_active"] is False
    assert body["role"] == "supervisor"


def test_admin_cannot_delete_own_account(client, admin_headers, admin_user):
    resp = client.delete(f"/api/v1/users/{admin_user.id}", headers=admin_headers)
    assert resp.status_code == 400


def test_admin_can_delete_other_user(client, admin_headers, student_user):
    resp = client.delete(f"/api/v1/users/{student_user.id}", headers=admin_headers)
    assert resp.status_code == 204
    resp = client.get(f"/api/v1/users/{student_user.id}", headers=admin_headers)
    assert resp.status_code == 404


def test_get_nonexistent_user_404(client, admin_headers):
    resp = client.get("/api/v1/users/999999", headers=admin_headers)
    assert resp.status_code == 404
