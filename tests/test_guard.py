import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
spec = importlib.util.spec_from_file_location("guard", Path(__file__).resolve().parents[1] / "__init__.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
IDS = dict(session_id="s", task_id="t", turn_id="turn", api_request_id="request")
class GuardTests(unittest.TestCase):
    def setUp(self):
        g._loaded.clear()
        g._curator_requests.clear()
        self.bg = patch.object(g, "_is_background", return_value=True)
        self.bg.start()
        self.addCleanup(self.bg.stop)
        self.targets = patch.object(g, "_curator_target", side_effect=lambda n: n in {"source", "umbrella"})
        self.targets.start()
        self.addCleanup(self.targets.stop)
    def call(self, action="patch", name="source", **kw):
        ids=kw.pop("ids", IDS)
        return g._pre_tool_call("skill_manage", dict(action=action,name=name,**kw), **ids)
    def mark(self, **kw):
        g._on_pre_api_request(**dict(IDS,platform="curator",**kw))
    def test_unrelated_review_blocked(self):
        self.assertEqual(self.call()["action"],"block")
    def test_scoped_review_allowed(self):
        g._remember("s","source")
        self.assertIsNone(self.call(content="Reusable rule"))
        self.assertEqual(self.call(content="UPDATE: 2026-01-01")["action"],"block")
    def test_review_delete_and_remove_blocked(self):
        g._remember("s","source")
        self.assertEqual(self.call("delete",absorbed_into="umbrella")["action"],"block")
        self.assertEqual(self.call("remove_file")["action"],"block")
    def test_curator_patch_and_support(self):
        self.mark()
        for action in ("patch","edit","write_file","remove_file"):
            self.assertIsNone(self.call(action,content="Exact source — 2026-01-01"))
    def test_curator_archive(self):
        self.mark()
        self.assertIsNone(self.call("delete",absorbed_into="umbrella"))
        for target in (None,"","source","unmanaged"):
            self.assertEqual(self.call("delete",absorbed_into=target)["action"],"block")
    def test_protected_and_unmanaged(self):
        self.mark()
        self.assertEqual(self.call(name="protected")["action"],"block")
        self.assertEqual(self.call(name="unmanaged")["action"],"block")
    def test_id_mismatch(self):
        self.mark()
        for field in IDS:
            self.assertEqual(self.call(ids=dict(IDS,**{field:"different"}))["action"],"block")
            self.assertEqual(self.call(ids=dict(IDS,**{field:""}))["action"],"block")
    def test_no_argument_spoofing(self):
        self.assertEqual(self.call(platform="curator",api_request_id="request")["action"],"block")
    def test_wrong_platform_clears(self):
        self.mark()
        g._on_pre_api_request(platform="telegram",**IDS)
        self.assertEqual(self.call()["action"],"block")
    def test_expiry(self):
        with patch.object(g.time,"monotonic",return_value=10):self.mark()
        with patch.object(g.time,"monotonic",return_value=10+g._CURATOR_TTL):
            self.assertEqual(self.call()["action"],"block")
    def test_batch_protected(self):
        self.mark()
        ops={"operations":[{"action":"patch","name":"source"},{"action":"patch","name":"protected"}]}
        self.assertEqual(g._pre_tool_call("skill_manage",ops,**IDS)["action"],"block")
    def test_foreground(self):
        with patch.object(g,"_is_background",return_value=False):
            self.assertIsNone(self.call("delete"))
    def test_registration(self):
        class C:
            hooks={}
            def register_hook(self,n,f):self.hooks[n]=f
        c=C();g.register(c)
        self.assertEqual(set(c.hooks),{"pre_api_request","pre_tool_call","on_skill_lifecycle"})
if __name__=="__main__":unittest.main()
