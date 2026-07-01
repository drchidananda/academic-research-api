def _create_project_with_enrolled_student(client, supervisor_headers, student_user):
    project = client.post(
        "/api/v1/projects",
        json={"title": "NLP Research", "description": "desc"},
        headers=supervisor_headers,
    ).json()
    client.post(
        f"/api/v1/projects/{project['id']}/enrollments",
        json={"student_id": student_user.id},
        headers=supervisor_headers,
    )
    return project


def test_student_can_submit_to_enrolled_project(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    resp = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft 1", "content": "My findings..."},
        headers=student_headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "submitted"
    assert body["student_id"] == student_user.id


def test_student_cannot_submit_without_enrollment(client, supervisor_headers, student_headers):
    project = client.post(
        "/api/v1/projects",
        json={"title": "Unenrolled project", "description": "d"},
        headers=supervisor_headers,
    ).json()
    resp = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "content"},
        headers=student_headers,
    )
    assert resp.status_code == 403


def test_supervisor_cannot_create_submission(client, supervisor_headers, student_user):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    resp = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "content"},
        headers=supervisor_headers,
    )
    assert resp.status_code == 403


def test_submission_visibility_is_scoped(
    client, supervisor_headers, student_headers, student_user, other_student_headers
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "content"},
        headers=student_headers,
    )

    mine = client.get("/api/v1/submissions", headers=student_headers).json()
    assert len(mine) == 1

    unrelated = client.get("/api/v1/submissions", headers=other_student_headers).json()
    assert unrelated == []

    supervisor_view = client.get("/api/v1/submissions", headers=supervisor_headers).json()
    assert len(supervisor_view) == 1


def test_student_can_edit_own_submission_before_review(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()

    resp = client.patch(
        f"/api/v1/submissions/{submission['id']}",
        json={"content": "v2 - revised"},
        headers=student_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["content"] == "v2 - revised"


def test_other_student_cannot_edit_submission(
    client, supervisor_headers, student_headers, student_user, other_student_headers
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()

    resp = client.patch(
        f"/api/v1/submissions/{submission['id']}",
        json={"content": "hijacked"},
        headers=other_student_headers,
    )
    assert resp.status_code == 403


def test_supervisor_can_review_submission(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()

    resp = client.post(
        f"/api/v1/submissions/{submission['id']}/review",
        json={"status": "approved", "grade": 92.5, "feedback": "Great work"},
        headers=supervisor_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "approved"
    assert body["grade"] == 92.5
    assert body["reviewed_at"] is not None


def test_student_cannot_review_own_submission(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()

    resp = client.post(
        f"/api/v1/submissions/{submission['id']}/review",
        json={"status": "approved", "grade": 100},
        headers=student_headers,
    )
    assert resp.status_code == 403


def test_cannot_edit_submission_after_review(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()
    client.post(
        f"/api/v1/submissions/{submission['id']}/review",
        json={"status": "approved", "grade": 88},
        headers=supervisor_headers,
    )

    resp = client.patch(
        f"/api/v1/submissions/{submission['id']}",
        json={"content": "too late"},
        headers=student_headers,
    )
    assert resp.status_code == 400


def test_student_can_delete_own_unreviewed_submission(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()
    resp = client.delete(f"/api/v1/submissions/{submission['id']}", headers=student_headers)
    assert resp.status_code == 204


def test_student_cannot_delete_reviewed_submission(
    client, supervisor_headers, student_headers, student_user
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()
    client.post(
        f"/api/v1/submissions/{submission['id']}/review",
        json={"status": "rejected", "feedback": "Needs work"},
        headers=supervisor_headers,
    )
    resp = client.delete(f"/api/v1/submissions/{submission['id']}", headers=student_headers)
    assert resp.status_code == 400


def test_admin_can_delete_any_submission(
    client, supervisor_headers, student_headers, student_user, admin_headers
):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()
    resp = client.delete(f"/api/v1/submissions/{submission['id']}", headers=admin_headers)
    assert resp.status_code == 204


def test_submission_not_found(client, admin_headers):
    resp = client.get("/api/v1/submissions/999999", headers=admin_headers)
    assert resp.status_code == 404


def test_grade_out_of_range_rejected(client, supervisor_headers, student_headers, student_user):
    project = _create_project_with_enrolled_student(client, supervisor_headers, student_user)
    submission = client.post(
        "/api/v1/submissions",
        json={"project_id": project["id"], "title": "Draft", "content": "v1"},
        headers=student_headers,
    ).json()
    resp = client.post(
        f"/api/v1/submissions/{submission['id']}/review",
        json={"status": "approved", "grade": 150},
        headers=supervisor_headers,
    )
    assert resp.status_code == 422
