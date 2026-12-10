"""Offline regression checks for the installed Hermes plugin contract."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import tempfile
import os

spec = importlib.util.spec_from_file_location("compat_plugin", Path(__file__).resolve().parents[1] / "__init__.py", submodule_search_locations=[str(Path(__file__).resolve().parents[1])])
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)

class CompatibilityTests(unittest.TestCase):
    def test_background_provenance_is_session_scoped(self):
        plugin._loaded.clear()
        with patch.object(plugin, "_is_background", return_value=False):
            plugin._on_skill_lifecycle(action="loaded", skill_name="example-skill", session_id="a", task_id="a-task")
        self.assertIn("example-skill", plugin._used("a", "a-task"))
        self.assertNotIn("example-skill", plugin._used("b", "b-task"))
        with patch.object(plugin, "_is_background", return_value=True):
            self.assertEqual(plugin._pre_tool_call("skill_manage", {"action": "delete", "name": "example-skill"}, session_id="a")["action"], "block")
            self.assertEqual(plugin._pre_tool_call("skill_manage", {"action": "edit", "name": "example-skill"}, session_id="b")["action"], "block")
