from fastapi.testclient import TestClient
from backend.auth import AuthStore

TEST_PASSWORD = "test-only-password-12345"


class AdminClient(TestClient):
    """Existing model tests run behind a real authenticated administrator session."""
    def __enter__(self):
        auth = AuthStore(self.app.state.settings.data_dir / "auth.sqlite3")
        if not auth.first_admin():
            auth.create_user("admin", TEST_PASSWORD, role="admin", must_change=False)
        result = super().__enter__()
        response = self.post("/api/auth/login", json={"username": "admin", "password": TEST_PASSWORD})
        assert response.status_code == 200, response.text
        return result
