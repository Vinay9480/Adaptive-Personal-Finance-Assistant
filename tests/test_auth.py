"""
Authentication route tests — Phase 2.
Run: pytest tests/test_auth.py -v
"""

import pytest
from app import create_app
from app.extensions import db as _db


@pytest.fixture(scope="module")
def app():
    """Testing Flask app — seed once, then yield WITHOUT an active app context."""
    flask_app = create_app("testing")
    # Seed inside a short-lived context, then close it
    with flask_app.app_context():
        from app.services.seed_service import run_all_seeds
        run_all_seeds(verbose=False)
    # Yield the app — no active app context; each client push their own
    yield flask_app


@pytest.fixture
def client(app):
    """Fresh test client per test with clean DB session."""
    with app.test_client() as c:
        yield c
    # Clean up any dangling transactions after each test
    with app.app_context():
        from app.extensions import db
        db.session.remove()


def get_csrf(client, url):
    """Fetch a page and extract the CSRF token from the hidden input."""
    resp = client.get(url)
    html = resp.data.decode()
    import re
    m = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', html)
    return m.group(1) if m else ""


def has_flash(resp, text):
    """Check for flash message — handles HTML entity encoding (e.g. ' → &#39;)."""
    import html
    decoded = html.unescape(resp.data.decode())
    return text in decoded or f'data-message="{text}"' in decoded


def flash_messages(resp):
    """Return list of all flash messages in the response."""
    import re, html
    msgs = re.findall(r'data-message="([^"]+)"', resp.data.decode())
    return [html.unescape(m) for m in msgs]


class TestAuthRoutes:

    def test_login_page_loads(self, client):
        resp = client.get("/login")
        assert resp.status_code == 200
        assert b"Sign In" in resp.data

    def test_register_page_loads(self, client):
        resp = client.get("/register")
        assert resp.status_code == 200
        assert b"Create" in resp.data

    def test_register_new_user(self, client):
        csrf = get_csrf(client, "/register")
        resp = client.post("/register", data={
            "full_name":    "Test User",
            "email":        "testuser@test.com",
            "password":     "test1234",
            "confirm":      "test1234",
            "csrf_token":   csrf,
        }, follow_redirects=True)
        assert resp.status_code == 200
        # Should land on onboarding
        assert b"Setup" in resp.data or b"step" in resp.data.lower() or b"about" in resp.data.lower()

    def test_register_duplicate_email(self, client):
        csrf = get_csrf(client, "/register")
        resp = client.post("/register", data={
            "full_name":  "Duplicate",
            "email":      "demo@financeiq.com",
            "password":   "test1234",
            "confirm":    "test1234",
            "csrf_token": csrf,
        }, follow_redirects=True)
        assert has_flash(resp, "An account with that email already exists.")

    def test_register_password_mismatch(self, client):
        csrf = get_csrf(client, "/register")
        resp = client.post("/register", data={
            "full_name":  "Mismatch User",
            "email":      "mismatch@test.com",
            "password":   "test1234",
            "confirm":    "different",
            "csrf_token": csrf,
        }, follow_redirects=True)
        # WTForms renders the error directly in the template
        assert b"Passwords must match" in resp.data or b"match" in resp.data.lower()

    def test_login_valid_credentials(self, client):
        csrf = get_csrf(client, "/login")
        resp = client.post("/login", data={
            "email":      "demo@financeiq.com",
            "password":   "demo123",
            "csrf_token": csrf,
        }, follow_redirects=True)
        assert resp.status_code == 200
        assert b"Dashboard" in resp.data or b"FinanceIQ" in resp.data

    def test_login_wrong_password(self, client):
        csrf = get_csrf(client, "/login")
        resp = client.post("/login", data={
            "email":      "demo@financeiq.com",
            "password":   "wrongpass",
            "csrf_token": csrf,
        }, follow_redirects=True)
        assert has_flash(resp, "Invalid email or password. Please try again.")

    def test_login_nonexistent_email(self, client):
        csrf = get_csrf(client, "/login")
        resp = client.post("/login", data={
            "email":      "nobody@test.com",
            "password":   "test1234",
            "csrf_token": csrf,
        }, follow_redirects=True)
        assert has_flash(resp, "Invalid email or password. Please try again.")

    def test_dashboard_requires_login(self, app):
        """Fresh client with no session must redirect to login."""
        with app.test_client() as fresh_client:
            resp = fresh_client.get("/dashboard", follow_redirects=False)
            assert resp.status_code == 302
            assert "/login" in resp.headers["Location"]

    def test_logout(self, client):
        csrf = get_csrf(client, "/login")
        client.post("/login", data={
            "email":      "demo@financeiq.com",
            "password":   "demo123",
            "csrf_token": csrf,
        })
        resp = client.get("/logout", follow_redirects=True)
        assert has_flash(resp, "You've been logged out successfully.")

    def test_all_demo_passwords(self, app):
        """Verify all five demo accounts authenticate correctly — isolated clients."""
        creds = [
            ("demo@financeiq.com",  "demo123"),
            ("riya@financeiq.com",  "demo123"),
            ("priya@financeiq.com", "demo123"),
            ("arjun@financeiq.com", "demo123"),
            ("admin@financeiq.com", "admin123"),
        ]
        for email, password in creds:
            with app.test_client() as c:
                csrf = get_csrf(c, "/login")
                resp = c.post("/login", data={
                    "email":      email,
                    "password":   password,
                    "csrf_token": csrf,
                }, follow_redirects=True)
                assert resp.status_code == 200, f"Login failed for {email}"
                assert b"Dashboard" in resp.data or b"FinanceIQ" in resp.data, \
                    f"Dashboard not reached for {email}"
