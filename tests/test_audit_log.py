"""Tests for the audit_log module (agent-services-hive#116).

No test framework was previously vendored into this repo (no pytest dependency, no tests/
directory) — using stdlib unittest here deliberately avoids adding a new dependency for this
narrow addition.

audit_log.py has zero external dependencies (stdlib only), so it's loaded directly by file path
rather than via `import docker_mcp...` — going through the package `__init__.py` would pull in
the full MCP server (server.py -> requires the `mcp`/`python-on-whales` packages), which aren't
necessarily installed in every environment this narrow module is tested from.

Run with: python3 -m unittest discover -s tests
"""
import importlib.util
import io
import json
import os
import unittest
from contextlib import redirect_stderr
from pathlib import Path

_MODULE_PATH = Path(__file__).resolve().parent.parent / "src" / "docker_mcp" / "audit_log.py"


def _load_audit_log_module():
    spec = importlib.util.spec_from_file_location("audit_log", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AuditLogTests(unittest.TestCase):
    def test_writes_one_prefixed_json_line_to_stderr(self):
        audit_log_module = _load_audit_log_module()

        buf = io.StringIO()
        with redirect_stderr(buf):
            audit_log_module.audit_log("start-container", "success", container_name="mcp-arr")

        lines = [line for line in buf.getvalue().splitlines() if line]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("[AUDIT] "))

        record = json.loads(lines[0][len("[AUDIT] "):])
        self.assertEqual(record["action"], "start-container")
        self.assertEqual(record["outcome"], "success")
        self.assertEqual(record["container_name"], "mcp-arr")
        self.assertIn("timestamp", record)
        self.assertIn("source", record)

    def test_source_reflects_mcp_audit_source_env_var(self):
        # audit_log.py resolves MCP_AUDIT_SOURCE at import/exec time, so set the env var
        # before loading this fresh module instance.
        os.environ["MCP_AUDIT_SOURCE"] = "mcp-docker-test"
        try:
            audit_log_module = _load_audit_log_module()

            buf = io.StringIO()
            with redirect_stderr(buf):
                audit_log_module.audit_log("stop-container", "error", error="boom")

            record = json.loads(buf.getvalue().strip()[len("[AUDIT] "):])
            self.assertEqual(record["source"], "mcp-docker-test")
            self.assertEqual(record["outcome"], "error")
            self.assertEqual(record["error"], "boom")
        finally:
            del os.environ["MCP_AUDIT_SOURCE"]

    def test_defaults_source_to_docker_mcp_when_env_unset(self):
        os.environ.pop("MCP_AUDIT_SOURCE", None)
        audit_log_module = _load_audit_log_module()

        buf = io.StringIO()
        with redirect_stderr(buf):
            audit_log_module.audit_log("restart-container", "success", container_name="x")

        record = json.loads(buf.getvalue().strip()[len("[AUDIT] "):])
        self.assertEqual(record["source"], "docker-mcp")


if __name__ == "__main__":
    unittest.main()
