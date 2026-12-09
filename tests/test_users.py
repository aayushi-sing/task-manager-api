import pytest


def test_admin_changes_role_for_existing_token(admin_client, employee_client, employee):
    task = {"title": "Plan the next release"}
    assert employee_client.post("/tasks", json=task).status_code == 403

    user_id = employee["user"]["id"]
    response = admin_client.patch(f"/users/{user_id}/role", json={"role": "manager"})
    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert response.json()["role"] == "manager"
    assert "hashed_password" not in response.json()

    assert employee_client.post("/tasks", json=task).status_code == 201


@pytest.mark.parametrize("client_fixture", ["manager_client", "employee_client"])
def test_non_admin_cannot_change_roles(request, client_fixture, admin):
    client = request.getfixturevalue(client_fixture)
    response = client.patch(f"/users/{admin['user']['id']}/role", json={"role": "employee"})
    assert response.status_code == 403


def test_unknown_user_returns_not_found(admin_client, admin):
    response = admin_client.patch(f"/users/{admin['user']['id'] + 1}/role", json={"role": "manager"})
    assert response.status_code == 404


def test_invalid_role_is_rejected(admin_client, employee):
    response = admin_client.patch(f"/users/{employee['user']['id']}/role", json={"role": "owner"})
    assert response.status_code == 422


def test_last_admin_cannot_demote_themselves(admin_client, admin):
    response = admin_client.patch(f"/users/{admin['user']['id']}/role", json={"role": "employee"})
    assert response.status_code == 409
    assert "last admin" in response.json()["detail"]
    assert admin_client.get("/auth/me").json()["role"] == "admin"


def test_admin_can_demote_themselves_after_promoting_another(admin_client, admin, employee):
    response = admin_client.patch(f"/users/{employee['user']['id']}/role", json={"role": "admin"})
    assert response.status_code == 200
    response = admin_client.patch(f"/users/{admin['user']['id']}/role", json={"role": "manager"})
    assert response.status_code == 200
    assert response.json()["role"] == "manager"
