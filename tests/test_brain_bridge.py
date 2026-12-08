import base64
import json
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVER = ROOT / "scripts" / "brain_bridge" / "server_agent.py"
HOST = ROOT / "scripts" / "brain_bridge" / "host_agent_v2.py"
TERMINAL = {"completed", "failed", "stopped", "timeout", "supervisor_lost"}


def call(repo, state, op, payload=None):
    encoded = base64.b64encode(json.dumps(payload or {}).encode()).decode()
    p = subprocess.run(
        [sys.executable, str(SERVER), "--repo", str(repo), "--state", str(state),
         op, "--payload", encoded],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=20,
    )
    output = (p.stdout or p.stderr).strip().splitlines()
    if not output:
        raise AssertionError("no JSON output: " + p.stderr)
    return p.returncode, json.loads(output[-1])


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.repo = self.base / "repo"
        self.state = self.base / "bridge" / "state"
        (self.repo / "runners").mkdir(parents=True)
        (self.repo / "runners" / "ok.py").write_text("print('SMOKE_OK')\n")
        (self.repo / "runners" / "fail.py").write_text("raise SystemExit(7)\n")
        (self.repo / "runners" / "sleep.py").write_text("import time\ntime.sleep(30)\n")

    def tearDown(self):
        self.tmp.cleanup()

    def submit(self, script, timeout=20):
        rc, result = call(self.repo, self.state, "submit", {
            "script": "runners/" + script, "args": [], "python": sys.executable,
            "env": {}, "timeout_seconds": timeout,
        })
        self.assertEqual(rc, 0, result)
        self.assertTrue(result.get("ok"), result)
        return result["job_id"]

    def wait_terminal(self, jid, timeout=12):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            rc, last = call(self.repo, self.state, "status", {"job_id": jid})
            self.assertEqual(rc, 0, last)
            if last.get("status") in TERMINAL:
                return last
            time.sleep(0.15)
        self.fail("job did not reach terminal state: " + repr(last))

    def test_success_persists_real_exit_code_and_logs(self):
        jid = self.submit("ok.py")
        result = self.wait_terminal(jid)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["exit_code"], 0)
        _, logs = call(self.repo, self.state, "logs", {"job_id": jid, "lines": 20})
        self.assertIn("SMOKE_OK", "\n".join(logs["lines"]))

    def test_nonzero_exit_code_is_preserved(self):
        jid = self.submit("fail.py")
        result = self.wait_terminal(jid)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["exit_code"], 7)

    def test_timeout_terminates_child_and_records_timeout(self):
        jid = self.submit("sleep.py", timeout=1)
        result = self.wait_terminal(jid)
        self.assertEqual(result["status"], "timeout")
        self.assertIsInstance(result["exit_code"], int)

    def test_stop_is_supervisor_owned_and_reaches_terminal_state(self):
        jid = self.submit("sleep.py")
        end = time.time() + 5
        while time.time() < end:
            _, status = call(self.repo, self.state, "status", {"job_id": jid})
            if status.get("status") == "running":
                break
            time.sleep(0.1)
        _, stopped = call(self.repo, self.state, "stop", {"job_id": jid})
        self.assertEqual(stopped["status"], "stop_requested")
        result = self.wait_terminal(jid)
        self.assertEqual(result["status"], "stopped")
        self.assertIsInstance(result["exit_code"], int)

    def test_single_active_job_policy(self):
        jid = self.submit("sleep.py", timeout=3)
        rc, rejected = call(self.repo, self.state, "submit", {
            "script": "runners/ok.py", "args": [], "python": sys.executable,
            "env": {}, "timeout_seconds": 10,
        })
        self.assertNotEqual(rc, 0)
        self.assertFalse(rejected.get("ok"))
        self.wait_terminal(jid)

    def test_sync_code_dispatches_without_job_id_and_checks_exact_sha(self):
        def git(cwd, *args):
            return subprocess.run(
                ["git", "-C", str(cwd), *args],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ).stdout.strip()

        target = self.repo
        git(target, "init")
        git(target, "config", "user.email", "bridge-test@example.invalid")
        git(target, "config", "user.name", "Bridge Test")
        (target / "README.md").write_text("old\\n")
        git(target, "add", "README.md")
        git(target, "commit", "-m", "target baseline")

        source = self.base / "source"
        source.mkdir()
        git(source, "init")
        git(source, "config", "user.email", "bridge-test@example.invalid")
        git(source, "config", "user.name", "Bridge Test")
        (source / "README.md").write_text("new bundle content\\n")
        git(source, "add", "README.md")
        git(source, "commit", "-m", "bundle target")
        git(source, "branch", "-M", "infra/test-sync")
        expected = git(source, "rev-parse", "HEAD")

        bundle = self.state.parent / "incoming.bundle"
        bundle.parent.mkdir(parents=True, exist_ok=True)
        git(source, "bundle", "create", str(bundle), "refs/heads/infra/test-sync")
        rc, result = call(self.repo, self.state, "sync_code", {
            "bundle_path": str(bundle),
            "branch": "refs/heads/infra/test-sync",
            "commit": expected,
        })
        self.assertEqual(rc, 0, result)
        self.assertTrue(result.get("ok"), result)
        self.assertEqual(result.get("head"), expected)
        self.assertEqual(git(target, "rev-parse", "HEAD"), expected)
        self.assertEqual((target / "README.md").read_text(), "new bundle content\\n")

    def test_rejects_script_path_outside_allowlist(self):
        rc, result = call(self.repo, self.state, "submit", {
            "script": "../outside.py", "args": [], "python": sys.executable,
            "env": {}, "timeout_seconds": 10,
        })
        self.assertNotEqual(rc, 0)
        self.assertFalse(result.get("ok"))


class HostSchemaTests(unittest.TestCase):
    def test_host_parser_accepts_only_explicit_task_schemas(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("host_agent_v2", str(HOST))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        body = mod.MARKER + json.dumps({"version": 1, "task": "status", "job_id": "a" * 32})
        self.assertEqual(mod.parse(body)["task"], "status")
        bad = mod.MARKER + json.dumps({"version": 1, "task": "submit", "script": "x.py"})
        with self.assertRaises(ValueError):
            mod.parse(bad)


if __name__ == "__main__":
    unittest.main()
