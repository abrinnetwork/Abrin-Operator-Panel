import os
import tempfile
import time
import unittest

from fastapi.testclient import TestClient

from abrin_panel.app import COOKIE, create_app
from abrin_panel.config import Settings
from abrin_panel.database import Database, password_hash, verify_password

ORIGIN = "https://panel.example.test"
TEST_PASSWORD = "only-for-test-fixtures-47"


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Settings(demo=True, public_url=ORIGIN, database=self.tmp.name + "/panel.db")
        self.app = create_app(self.cfg)
        self.db = self.app.state.db
        self.admin_id = self.db.create_user("test-admin", TEST_PASSWORD, "admin", "201")
        self.db.create_user("test-viewer", TEST_PASSWORD, "viewer")
        self.client = TestClient(self.app, base_url=ORIGIN)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.tmp.cleanup()

    def login(self, username="test-admin"):
        response = self.client.post("/api/login", json={"username": username, "password": TEST_PASSWORD},
                                    headers={"Origin": ORIGIN})
        self.assertEqual(response.status_code, 200)
        return {"Origin": ORIGIN, "X-CSRF-Token": response.json()["csrf"]}

    def test_authentication_required_every_private_endpoint(self):
        for path in ("snapshot", "me", "users", "audit"):
            self.assertEqual(self.client.get("/api/"+path).status_code, 401)

    def test_cookie_and_security_headers(self):
        self.login()
        # A fresh login rotates the previous session.
        response = self.client.post("/api/login", json={"username":"test-admin", "password":TEST_PASSWORD},
                                    headers={"Origin":ORIGIN})
        cookie = response.headers["set-cookie"]
        for value in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"):
            self.assertIn(value, cookie)
        page = self.client.get("/")
        self.assertIn("script-src 'self'", page.headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
        self.assertEqual(page.headers["cache-control"], "no-store")
        self.assertEqual(page.headers["x-content-type-options"], "nosniff")

    def test_origin_csrf_and_content_type(self):
        headers = self.login()
        self.assertEqual(self.client.post("/api/logout", json={}, headers={"Origin":"https://evil.example"}).status_code, 403)
        self.assertEqual(self.client.post("/api/logout", json={}, headers={"Origin":ORIGIN}).status_code, 403)
        self.assertEqual(self.client.post("/api/logout", content="{}", headers=headers).status_code, 415)
        self.assertEqual(self.client.post("/api/logout", json={}, headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/me").status_code, 401)

    def test_viewer_cannot_mutate_or_read_audit(self):
        headers = self.login("test-viewer")
        self.assertEqual(self.client.get("/api/users").status_code, 403)
        self.assertEqual(self.client.get("/api/audit").status_code, 403)
        self.assertEqual(self.client.post("/api/actions", json={"action":"hangup"}, headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/users", json={"username":"someone", "password":TEST_PASSWORD}, headers=headers).status_code, 403)

    def test_password_change_revokes_every_session(self):
        headers = self.login()
        token = self.client.cookies.get(COOKIE)
        response = self.client.post("/api/password", json={"current":TEST_PASSWORD,"password":"a-new-password-for-test"}, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.db.resolve(token))
        self.assertEqual(self.client.get("/api/me").status_code, 401)

    def test_disable_revokes_existing_session(self):
        token, _ = self.db.session(self.admin_id)
        self.assertIsNotNone(self.db.resolve(token))
        self.db.disable(self.admin_id)
        self.assertIsNone(self.db.resolve(token))

    def test_idle_and_absolute_session_expiration(self):
        token, _ = self.db.session(self.admin_id)
        with self.db.connect() as conn:
            conn.execute("UPDATE sessions SET touched=?", (time.time()-2000,))
        self.assertIsNone(self.db.resolve(token))
        token, _ = self.db.session(self.admin_id)
        with self.db.connect() as conn:
            conn.execute("UPDATE sessions SET created=?", (time.time()-30000,))
        self.assertIsNone(self.db.resolve(token))

    def test_login_throttle_persists(self):
        for _ in range(8):
            response = self.client.post("/api/login", json={"username":"nobody", "password":"wrong"}, headers={"Origin":ORIGIN})
            self.assertEqual(response.status_code, 401)
        response = self.client.post("/api/login", json={"username":"nobody", "password":"wrong"}, headers={"Origin":ORIGIN})
        self.assertEqual(response.status_code, 429)
        reopened = Database(self.cfg.database)
        self.assertFalse(reopened.throttle("login-account:nobody", 8, 300))

    def test_oversized_and_unknown_fields_rejected_without_echoing_password(self):
        response = self.client.post("/api/login", json={"username":"test-admin", "password":"x"*18000}, headers={"Origin":ORIGIN})
        self.assertEqual(response.status_code, 413)
        response = self.client.post("/api/login", json={"username":"test-admin","password":TEST_PASSWORD,"ami_secret":"not-allowed"}, headers={"Origin":ORIGIN})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(TEST_PASSWORD, response.text)
        self.assertNotIn("ami_secret", response.text)

    def test_host_allowlist(self):
        self.assertEqual(self.client.get("/api/public",headers={"Host":"attacker.example"}).status_code, 400)

    def test_demo_is_viewer_with_no_ami_or_controls(self):
        response=self.client.post("/api/demo", json={}, headers={"Origin":ORIGIN})
        self.assertEqual(response.json()["role"], "viewer")
        response=self.client.get("/api/snapshot")
        self.assertEqual(response.json()["mode"], "demo")
        self.assertFalse(response.json()["controls_enabled"])
        self.assertTrue(all(not call["can_control"] for call in response.json()["calls"]))

    def test_admin_cannot_disable_self(self):
        headers=self.login()
        self.assertEqual(self.client.post(f"/api/users/{self.admin_id}/disable",json={},headers=headers).status_code,409)

    def test_create_user_and_restrict_operator_inventory(self):
        headers=self.login()
        response=self.client.post("/api/users",json={"username":"new-viewer","password":TEST_PASSWORD,"role":"viewer"},headers=headers)
        self.assertEqual(response.status_code,200)
        response=self.client.post("/api/users",json={"username":"new-operator","password":TEST_PASSWORD,"role":"operator","extension":"201"},headers=headers)
        self.assertEqual(response.status_code,422)

    def test_no_secrets_in_snapshot_or_audit(self):
        self.login()
        text=self.client.get("/api/snapshot").text+self.client.get("/api/audit").text
        for secret in (TEST_PASSWORD,"scrypt$","Secret:","/etc/amportal.conf"):
            self.assertNotIn(secret,text)

    def test_password_hashes_and_database_permissions(self):
        first=password_hash(TEST_PASSWORD)
        self.assertNotEqual(first,password_hash(TEST_PASSWORD))
        self.assertTrue(verify_password(TEST_PASSWORD,first))
        self.assertFalse(verify_password("wrong-password",first))
        self.assertEqual(os.stat(self.cfg.database).st_mode & 0o777,0o600)

    def test_duplicate_action_key_never_claimed_twice(self):
        self.assertTrue(self.db.claim_action(self.admin_id,"one-test-request-123"))
        self.assertFalse(self.db.claim_action(self.admin_id,"one-test-request-123"))
        self.assertTrue(self.db.claim_action(self.admin_id+1,"one-test-request-123"))

    def test_live_requires_https_secret_and_tls_for_remote_ami(self):
        for cfg in (Settings(public_url="http://panel.test",ami_secret="test"),
                    Settings(public_url=ORIGIN),
                    Settings(public_url=ORIGIN,ami_secret="test",ami_host="10.0.0.4"),
                    Settings(public_url=ORIGIN,ami_secret="test",controls_enabled=True)):
            with self.assertRaises(ValueError):
                cfg.validate()


if __name__ == "__main__":
    unittest.main()
