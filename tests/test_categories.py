"""
Category CRUD and permission tests.
"""


def create_category(client, name="Development", description="Dev work"):
    return client.post("/categories", json={"name": name, "description": description})


class TestCategoryCreation:
    def test_admin_can_create_category(self, admin_client):
        resp = create_category(admin_client)
        assert resp.status_code == 201
        assert resp.json()["name"] == "Development"

    def test_manager_can_create_category(self, manager_client):
        resp = create_category(manager_client)
        assert resp.status_code == 201

    def test_employee_cannot_create_category(self, employee_client):
        resp = create_category(employee_client)
        assert resp.status_code == 403

    def test_duplicate_category_name_rejected(self, admin_client):
        create_category(admin_client)
        resp = create_category(admin_client)
        assert resp.status_code == 409


class TestCategoryRetrieval:
    def test_any_user_can_list_categories(self, admin_client, employee_client):
        create_category(admin_client)
        resp = employee_client.get("/categories")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_get_nonexistent_category(self, admin_client):
        resp = admin_client.get("/categories/99999")
        assert resp.status_code == 404


class TestCategoryUpdate:
    def test_admin_can_update_category(self, admin_client):
        cat_id = create_category(admin_client).json()["id"]
        resp = admin_client.put(f"/categories/{cat_id}", json={"name": "Updated"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated"

    def test_employee_cannot_update_category(self, admin_client, employee_client):
        cat_id = create_category(admin_client).json()["id"]
        resp = employee_client.put(f"/categories/{cat_id}", json={"name": "Hacked"})
        assert resp.status_code == 403


class TestCategoryDeletion:
    def test_delete_empty_category(self, admin_client):
        cat_id = create_category(admin_client).json()["id"]
        resp = admin_client.delete(f"/categories/{cat_id}")
        assert resp.status_code == 204

    def test_delete_category_with_tasks_is_blocked(self, admin_client):
        cat_id = create_category(admin_client).json()["id"]
        admin_client.post("/tasks", json={
            "title": "Task in category",
            "priority": "medium",
            "status": "todo",
            "category_id": cat_id,
            "due_date": "2027-01-01T00:00:00",
        })
        resp = admin_client.delete(f"/categories/{cat_id}")
        assert resp.status_code == 409

    def test_employee_cannot_delete_category(self, admin_client, employee_client):
        cat_id = create_category(admin_client).json()["id"]
        resp = employee_client.delete(f"/categories/{cat_id}")
        assert resp.status_code == 403