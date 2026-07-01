"""
Task CRUD and role-based access control tests.
"""


def create_task(client, **overrides):
    """Helper to create a task with sensible defaults."""
    payload = {
        "title": "Test Task",
        "description": "Test description",
        "priority": "medium",
        "status": "todo",
        "due_date": "2027-01-01T00:00:00",
        **overrides,
    }
    return client.post("/tasks", json=payload)


class TestTaskCreation:
    def test_admin_can_create_task(self, admin_client):
        resp = create_task(admin_client)
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Test Task"
        assert data["status"] == "todo"

    def test_manager_can_create_task(self, manager_client):
        resp = create_task(manager_client)
        assert resp.status_code == 201

    def test_employee_cannot_create_task(self, employee_client):
        resp = create_task(employee_client)
        assert resp.status_code == 403

    def test_create_task_with_invalid_category(self, admin_client):
        resp = create_task(admin_client, category_id=99999)
        assert resp.status_code == 404

    def test_create_task_with_invalid_due_date(self, admin_client):
        resp = create_task(admin_client, due_date="2020-01-01T00:00:00")
        assert resp.status_code == 422

    def test_manager_cannot_assign_to_admin(self, manager_client, admin):
        admin_id = admin["user"]["id"]
        resp = create_task(manager_client, assigned_to_id=admin_id)
        assert resp.status_code == 403

    def test_admin_can_assign_to_employee(self, admin_client, employee):
        employee_id = employee["user"]["id"]
        resp = create_task(admin_client, assigned_to_id=employee_id)
        assert resp.status_code == 201
        assert resp.json()["assigned_to_id"] == employee_id


class TestTaskVisibility:
    def test_admin_sees_all_tasks(self, admin_client, manager_client, employee_client, employee):
        employee_id = employee["user"]["id"]
        create_task(manager_client, assigned_to_id=employee_id)
        create_task(admin_client)

        resp = admin_client.get("/tasks")
        assert resp.status_code == 200
        assert resp.json()["total"] == 2

    def test_employee_sees_only_assigned_tasks(
        self, admin_client, manager_client, employee_client, employee
    ):
        employee_id = employee["user"]["id"]
        create_task(admin_client, assigned_to_id=employee_id)
        create_task(manager_client)

        resp = employee_client.get("/tasks")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["assigned_to_id"] == employee_id

    def test_employee_cannot_get_unassigned_task(self, admin_client, employee_client):
        task_id = create_task(admin_client).json()["id"]
        resp = employee_client.get(f"/tasks/{task_id}")
        assert resp.status_code == 404


class TestTaskUpdate:
    def test_admin_can_update_any_task(self, admin_client, manager_client):
        task_id = create_task(manager_client).json()["id"]
        resp = admin_client.put(f"/tasks/{task_id}", json={"status": "done"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "done"

    def test_manager_can_update_own_task(self, manager_client):
        task_id = create_task(manager_client).json()["id"]
        resp = manager_client.put(f"/tasks/{task_id}", json={"title": "Updated"})
        assert resp.status_code == 200
        assert resp.json()["title"] == "Updated"

    def test_manager_cannot_update_others_task(self, admin_client, manager_client):
        task_id = create_task(admin_client).json()["id"]
        resp = manager_client.put(f"/tasks/{task_id}", json={"title": "Hacked"})
        assert resp.status_code == 403

    def test_employee_can_update_status_on_assigned_task(
        self, admin_client, employee_client, employee
    ):
        employee_id = employee["user"]["id"]
        task_id = create_task(admin_client, assigned_to_id=employee_id).json()["id"]
        resp = employee_client.put(f"/tasks/{task_id}", json={"status": "in_progress"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_employee_cannot_update_disallowed_field(
        self, admin_client, employee_client, employee
    ):
        employee_id = employee["user"]["id"]
        task_id = create_task(admin_client, assigned_to_id=employee_id).json()["id"]
        resp = employee_client.put(f"/tasks/{task_id}", json={"title": "Hacked"})
        assert resp.status_code == 403

    def test_update_nonexistent_task(self, admin_client):
        resp = admin_client.put("/tasks/99999", json={"status": "done"})
        assert resp.status_code == 404


class TestTaskDeletion:
    def test_admin_can_delete_task(self, admin_client):
        task_id = create_task(admin_client).json()["id"]
        resp = admin_client.delete(f"/tasks/{task_id}")
        assert resp.status_code == 204

        get_resp = admin_client.get(f"/tasks/{task_id}")
        assert get_resp.status_code == 404

    def test_manager_cannot_delete_task(self, manager_client):
        task_id = create_task(manager_client).json()["id"]
        resp = manager_client.delete(f"/tasks/{task_id}")
        assert resp.status_code == 403

    def test_employee_cannot_delete_task(self, admin_client, employee_client, employee):
        employee_id = employee["user"]["id"]
        task_id = create_task(admin_client, assigned_to_id=employee_id).json()["id"]
        resp = employee_client.delete(f"/tasks/{task_id}")
        assert resp.status_code == 403


class TestTaskFiltering:
    def test_filter_by_status(self, admin_client):
        create_task(admin_client, status="todo")
        create_task(admin_client, status="done", title="Done Task")

        resp = admin_client.get("/tasks?status=todo")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["status"] == "todo"

    def test_filter_by_priority(self, admin_client):
        create_task(admin_client, priority="high")
        create_task(admin_client, priority="low", title="Low Priority")

        resp = admin_client.get("/tasks?priority=high")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["priority"] == "high"

    def test_search_by_title(self, admin_client):
        create_task(admin_client, title="Fix login bug")
        create_task(admin_client, title="Write unit tests")

        resp = admin_client.get("/tasks?search=login")
        data = resp.json()
        assert data["total"] == 1
        assert "login" in data["items"][0]["title"].lower()

    def test_pagination(self, admin_client):
        for i in range(5):
            create_task(admin_client, title=f"Task {i}")

        resp = admin_client.get("/tasks?page=1&limit=2")
        data = resp.json()
        assert len(data["items"]) == 2
        assert data["total"] == 5
        assert data["total_pages"] == 3