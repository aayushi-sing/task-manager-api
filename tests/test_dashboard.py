"""
Dashboard aggregation tests -- verifies correct counts and role-scoped visibility.
"""


def create_task(client, **overrides):
    payload = {
        "title": "Task",
        "priority": "medium",
        "status": "todo",
        "due_date": "2027-01-01T00:00:00",
        **overrides,
    }
    return client.post("/tasks", json=payload)


class TestDashboardCounts:
    def test_admin_sees_org_wide_stats(self, admin_client, manager_client):
        create_task(admin_client, status="done", title="Task 1")
        create_task(admin_client, status="todo", title="Task 2")
        create_task(manager_client, status="in_progress", title="Task 3")

        resp = admin_client.get("/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_tasks"] == 3
        assert data["completed"] == 1
        assert data["pending"] == 2

    def test_employee_sees_only_own_stats(self, admin_client, employee_client, employee):
        employee_id = employee["user"]["id"]
        create_task(admin_client, assigned_to_id=employee_id, status="done", title="Mine")
        create_task(admin_client, status="todo", title="Not mine")

        resp = employee_client.get("/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_tasks"] == 1
        assert data["completed"] == 1

    def test_high_priority_count(self, admin_client):
        create_task(admin_client, priority="high", title="High 1")
        create_task(admin_client, priority="high", title="High 2")
        create_task(admin_client, priority="low", title="Low 1")

        data = admin_client.get("/dashboard").json()
        assert data["high_priority"] == 2

    def test_overdue_count(self, admin_client):
        create_task(admin_client, status="done", title="Done task")
        create_task(admin_client, status="todo", title="Current task")

        data = admin_client.get("/dashboard").json()
        assert data["overdue"] == 0

    def test_category_breakdown(self, admin_client):
        cat_id = admin_client.post("/categories", json={"name": "Backend"}).json()["id"]

        create_task(admin_client, category_id=cat_id, title="Task 1")
        create_task(admin_client, category_id=cat_id, title="Task 2")
        create_task(admin_client, title="Uncategorized")

        data = admin_client.get("/dashboard").json()
        assert data["total_tasks"] == 3

        backend = next(
            (b for b in data["by_category"] if b["category_name"] == "Backend"), None
        )
        assert backend is not None
        assert backend["task_count"] == 2

        uncategorized = next(
            (b for b in data["by_category"] if b["category_name"] is None), None
        )
        assert uncategorized is not None
        assert uncategorized["task_count"] == 1

    def test_dashboard_requires_auth(self, client):
        resp = client.get("/dashboard")
        assert resp.status_code == 401