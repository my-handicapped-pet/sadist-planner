import importlib.util
import tempfile
import unittest
from pathlib import Path

from sadist_task import bootstrap
from sadist_task.cli import default_root


class FakeRun:
    """Pretends to be python -m venv and pip, by creating the files they would."""

    def __init__(self, venv: Path, venv_fails: str | None = None, pip_fails: bool = False):
        self.venv, self.calls = venv, []
        self.venv_fails, self.pip_fails = venv_fails, pip_fails

    def __call__(self, argv):
        self.calls.append(argv)
        if "venv" in argv:
            if self.venv_fails:
                return 1, self.venv_fails
            bootstrap.venv_python(self.venv).parent.mkdir(parents=True, exist_ok=True)
            bootstrap.venv_python(self.venv).write_text("")
            return 0, ""
        return (1, "no network") if self.pip_fails else (0, "")

    def kinds(self):
        return ["venv" if "venv" in c else "pip" for c in self.calls]


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.req = self.dir / "requirements.txt"
        self.req.write_text("PyYAML>=6\n")
        self.venv = self.dir / "cache" / "venv"

    def ensure(self, run, version=(3, 12)):
        return bootstrap.ensure(self.req, self.venv, run=run, version=version, python="python3")

    def test_created_then_ok_without_touching_anything(self):
        run = FakeRun(self.venv)
        self.assertEqual(self.ensure(run), "created")
        self.assertEqual(run.kinds(), ["venv", "pip"])
        again = FakeRun(self.venv)
        self.assertEqual(self.ensure(again), "ok")
        self.assertEqual(again.calls, [])

    def test_changed_requirements_update_in_place(self):
        self.ensure(FakeRun(self.venv))
        self.req.write_text("PyYAML>=6.0.2\n")
        run = FakeRun(self.venv)
        self.assertEqual(self.ensure(run), "updated")
        self.assertEqual(run.kinds(), ["pip"])  # no rebuild

    def test_new_python_minor_version_rebuilds(self):
        self.ensure(FakeRun(self.venv), version=(3, 12))
        run = FakeRun(self.venv)
        self.assertEqual(self.ensure(run, version=(3, 13)), "created")
        self.assertEqual(run.kinds(), ["venv", "pip"])

    def test_missing_venv_package_gives_the_fix(self):
        run = FakeRun(self.venv, venv_fails="ensurepip is not available")
        with self.assertRaisesRegex(bootstrap.EnvError, "apt install python3-venv"):
            self.ensure(run)
        self.assertFalse((self.venv / bootstrap.STAMP).exists())

    def test_failed_pip_leaves_no_stamp_so_the_next_run_retries(self):
        with self.assertRaises(bootstrap.EnvError):
            self.ensure(FakeRun(self.venv, pip_fails=True))
        self.assertFalse((self.venv / bootstrap.STAMP).exists())
        retry = FakeRun(self.venv)
        self.assertEqual(self.ensure(retry), "created")  # unstamped means untrusted: rebuilt
        self.assertEqual(retry.kinds(), ["venv", "pip"])

    def test_venv_location(self):
        self.assertEqual(bootstrap.venv_dir({"SADIST_VENV": "/x/v"}), Path("/x/v"))
        self.assertEqual(bootstrap.venv_dir({"XDG_CACHE_HOME": "/c"}), Path("/c/sadist-planner/venv"))
        self.assertTrue(str(bootstrap.venv_dir({})).endswith(".cache/sadist-planner/venv"))

    def test_default_root_is_the_checkout_holding_the_launcher(self):
        self.assertTrue((default_root() / "tools" / "task").exists())

    @unittest.skipIf(importlib.util.find_spec("ensurepip") is None, "python3-venv not installed")
    def test_real_environment_builds_and_imports_yaml(self):
        import subprocess
        self.assertEqual(bootstrap.ensure(self.req, self.venv), "created")
        out = subprocess.run([str(bootstrap.venv_python(self.venv)), "-c", "import yaml"], capture_output=True)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(bootstrap.ensure(self.req, self.venv), "ok")


if __name__ == "__main__":
    unittest.main(verbosity=0)
