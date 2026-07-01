def _create_project(client, headers, title="ML for Genomics"):
    return client.post(
        "/api/v1/projects",
        json={"title": title, "description": "A research project"},
        headers=headers,
    )


def test_supervisor_can_create_project(client, supervisor_headers, supervisor_user):
    resp = _create_project(client, supervisor_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["supervisor_id"] == supervisor_user.id
    assert body["status"] == "proposed"


def test_student_cannot_create_project(client, student_headers):
    resp = _create_project(client, student_headers)
    assert resp.status_code == 403


def test_admin_can_create_project_for_a_supervisor(client, admin_headers, supervisor_user):
    resp = client.post(
        "/api/v1/projects",
        json={
            "title": "Admin-assigned project",
            "description": "desc",
            "supervisor_id": supervisor_user.id,
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["supervisor_id"] == supervisor_user.id


def test_admin_create_project_rejects_non_supervisor_id(client, admin_headers, student_user):
    resp = client.post(
        "/api/v1/projects",
        json={"title": "Bad project", "description": "d", "supervisor_id": student_user.id},
        headers=admin_headers,
    )
    assert resp.status_code == 400


def test_supervisor_forced_to_own_id_regardless_of_payload(
    client, supervisor_headers, supervisor_user, other_supervisor_user
):
    resp = client.post(
        "/api/v1/projects",
        json={
            "title": "Sneaky reassignment",
            "description": "d",
            "supervisor_id": other_supervisor_user.id,
        },
        headers=supervisor_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["supervisor_id"] == supervisor_user.id


def test_project_list_is_scoped_by_role(
    client, supervisor_headers, other_supervisor_user, admin_headers, supervisor_user, db_session
):
    _create_project(client, supervisor_headers, title="Owned by supervisor")

    resp = client.post(
        "/api/v1/projects",
        json={
            "title": "Owned by other supervisor",
            "description": "d",
            "supervisor_id": other_supervisor_user.id,
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201

    mine = client.get("/api/v1/projects", headers=supervisor_headers).json()
    assert all(p["supervisor_id"] == supervisor_user.id for p in mine)
    assert len(mine) == 1

    everything = client.get("/api/v1/projects", headers=admin_headers).json()
    assert len(everything) == 2


def test_student_only_sees_enrolled_projects(
    client, supervisor_headers, student_headers, student_user
):
    created = _create_project(client, supervisor_headers).json()

    before = client.get("/api/v1/projects", headers=student_headers).json()
    assert before == []

    enroll = client.post(
        f"/api/v1/projects/{created['id']}/enrollments",
        json={"student_id": student_user.id},
        headers=supervisor_headers,
    )
    assert enroll.status_code == 201

    after = client.get("/api/v1/projects", headers=student_headers).json()
    assert len(after) == 1
    assert after[0]["id"] == created["id"]


def test_student_cannot_view_unenrolled_project(client, supervisor_headers, student_headers):
    created = _create_project(client, supervisor_headers).json()
    resp = client.get(f"/api/v1/projects/{created['id']}", headers=student_headers)
    assert resp.status_code == 403


def test_other_supervisor_cannot_manage_project(
    client, supervisor_headers, other_supervisor_headers
):
    created = _create_project(client, supervisor_headers).json()

    denied = client.patch(
        f"/api/v1/projects/{created['id']}",
        json={"title": "Hijacked"},
        headers=other_supervisor_headers,
    )
    assert denied.status_code == 403

    owner_ok = client.patch(
        f"/api/v1/projects/{created['id']}",
        json={"title": "Renamed by owner"},
        headers=supervisor_headers,
    )
    assert owner_ok.status_code == 200


def test_enroll_rejects_non_student(client, supervisor_headers, supervisor_user):
    created = _create_project(client, supervisor_headers).json()
    resp = client.post(
        f"/api/v1/projects/{created['id']}/enrollments",
        json={"student_id": supervisor_user.id},
        headers=supervisor_headers,
    )
    assert resp.status_code == 400


def test_enroll_duplicate_conflict(client, supervisor_headers, student_user):
    created = _create_project(client, supervisor_headers).json()
    first = client.post(
        f"/api/v1/projects/{created['id']}/enrollments",
        json={"student_id": student_user.id},
        headers=supervisor_headers,
    )
    assert first.status_code == 201
    second = client.post(
        f"/api/v1/projects/{created['id']}/enrollments",
        json={"student_id": student_user.id},
        headers=supervisor_headers,
    )
    assert second.status_code == 409


def test_unenroll_student(client, supervisor_headers, student_user):
    created = _create_project(client, supervisor_headers).json()
    client.post(
        f"/api/v1/projects/{created['id']}/enrollments",
        json={"student_id": student_user.id},
        headers=supervisor_headers,
    )
    resp = client.delete(
        f"/api/v1/projects/{created['id']}/enrollments/{student_user.id}",
        headers=supervisor_headers,
    )
    assert resp.status_code == 204


def test_admin_can_reassign_supervisor_but_supervisor_cannot(
    client, supervisor_headers, other_supervisor_user, admin_headers
):
    created = _create_project(client, supervisor_headers).json()

    denied = client.patch(
        f"/api/v1/projects/{created['id']}",
        json={"supervisor_id": other_supervisor_user.id},
        headers=supervisor_headers,
    )
    assert denied.status_code == 403

    allowed = client.patch(
        f"/api/v1/projects/{created['id']}",
        json={"supervisor_id": other_supervisor_user.id},
        headers=admin_headers,
    )
    assert allowed.status_code == 200
    assert allowed.json()["supervisor_id"] == other_supervisor_user.id


def test_delete_project(client, supervisor_headers):
    created = _create_project(client, supervisor_headers).json()
    resp = client.delete(f"/api/v1/projects/{created['id']}", headers=supervisor_headers)
    assert resp.status_code == 204
    follow_up = client.get(f"/api/v1/projects/{created['id']}", headers=supervisor_headers)
    assert follow_up.status_code == 404


def test_project_not_found(client, admin_headers):
    resp = client.get("/api/v1/projects/999999", headers=admin_headers)
    assert resp.status_code == 404
