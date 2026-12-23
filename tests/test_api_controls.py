import tempfile
import unittest
from fastapi.testclient import TestClient

from abrin_panel.app import create_app
from abrin_panel.config import Settings

ORIGIN="https://panel.example.test"
PASSWORD="control-test-password-2026"


class TestAdapter:
    """API authorization fixture, never a production AMI replacement."""
    def __init__(self):
        self.calls=[]

    async def close(self):
        pass


class LiveAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        cfg=Settings(public_url=ORIGIN,database=self.tmp.name+"/app.db",ami_secret="test-fixture",controls_enabled=True,
                     extensions=[{"id":"201"},{"id":"202"}])
        self.app=create_app(cfg)
        pbx=self.app.state.pbx
        self.adapter=TestAdapter()
        pbx.ami=self.adapter
        async def collector():
            import asyncio
            await asyncio.Event().wait()
        async def control(actor,action,target,call_id):
            self.adapter.calls.append((actor,action,target,call_id))
        pbx.run=collector
        pbx.control=control
        pbx.connected=True
        pbx.updated=__import__('time').time()
        self.app.state.db.create_user("test-admin",PASSWORD,"admin","201")
        self.app.state.db.create_user("test-operator",PASSWORD,"operator","201")
        self.app.state.db.create_user("test-viewer",PASSWORD,"viewer")
        self.client=TestClient(self.app,base_url=ORIGIN)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.tmp.cleanup()

    def headers(self,account="test-admin"):
        response=self.client.post("/api/login",json={"username":account,"password":PASSWORD},headers={"Origin":ORIGIN})
        self.assertEqual(response.status_code,200)
        return {"Origin":ORIGIN,"X-CSRF-Token":response.json()["csrf"],"X-Request-ID":"00001111-2222-3333-4444-555566667777"}

    def test_live_demo_endpoint_disabled(self):
        self.assertEqual(self.client.post("/api/demo",json={},headers={"Origin":ORIGIN}).status_code,404)

    def test_authorized_action_and_duplicate_rejected(self):
        headers=self.headers("test-operator")
        first=self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers)
        self.assertEqual(first.status_code,200)
        self.assertEqual(first.json()["status"],"accepted")
        second=self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers)
        self.assertEqual(second.status_code,409)
        self.assertEqual(len(self.adapter.calls),1)

    def test_live_controls_off_and_stale_stop_dispatch(self):
        headers=self.headers()
        self.app.state.cfg.controls_enabled=False
        self.assertEqual(self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers).status_code,403)
        self.app.state.cfg.controls_enabled=True
        self.app.state.pbx.updated=0
        self.assertEqual(self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers).status_code,503)
        self.assertEqual(self.adapter.calls,[])

    def test_schema_rejects_context_channel_and_feature_codes(self):
        headers=self.headers()
        for extra in ({"context":"from-internal"},{"channel":"PJSIP/202-any"},{"target":"*97"},{"target":"202\r\nAction: Command"}):
            response=self.client.post("/api/actions",json={"action":"dial","target":"202",**extra},headers=headers)
            self.assertEqual(response.status_code,422)
        self.assertEqual(self.adapter.calls,[])

    def test_unknown_ami_outcome_is_not_success_or_retried(self):
        async def fails(*args):
            raise TimeoutError()
        self.app.state.pbx.control=fails
        headers=self.headers()
        response=self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers)
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json()["detail"],"outcome_unknown_check_phone")
        again=self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers)
        self.assertEqual(again.status_code,409)
        self.assertEqual(self.app.state.db.audits()[0]["outcome"],"unknown")

    def test_viewer_cannot_dispatch_in_live_mode(self):
        headers=self.headers("test-viewer")
        response=self.client.post("/api/actions",json={"action":"dial","target":"202"},headers=headers)
        self.assertEqual(response.status_code,403)
        self.assertEqual(self.adapter.calls,[])

    def test_validation_never_echoes_invalid_password(self):
        marker="invalid-private-password-"*20
        response=self.client.post("/api/login",json={"username":"test-admin","password":marker},headers={"Origin":ORIGIN})
        self.assertEqual(response.status_code,422)
        self.assertNotIn(marker,response.text)


if __name__=="__main__":
    unittest.main()
