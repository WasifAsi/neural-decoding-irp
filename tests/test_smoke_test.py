"""Tests for scripts/smoke_test.py: the runner reports failures, and the real checks run."""
import importlib.util

import pytest

from irp.paths import REPO_ROOT

_spec = importlib.util.spec_from_file_location("smoke_test", REPO_ROOT / "scripts" / "smoke_test.py")
smoke = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smoke)

HAVE_DATA = (REPO_ROOT / "configs" / "paths.local.yaml").exists()


def _boom():
    raise RuntimeError("broken")


def test_runner_turns_exceptions_into_fail_and_nonzero_exit(capsys):
    res = smoke.run([("ok", lambda: (True, "fine")), ("bad", lambda: (False, "no")), ("crash", _boom)])
    assert [r[1] for r in res] == [True, False, False]
    assert "RuntimeError: broken" in res[2][2]
    assert smoke.report(res) == 1
    assert "2 FAILED" in capsys.readouterr().out
    assert smoke.report(res[:1]) == 0


def test_checks_without_data_pass():
    for name, ok, detail, _ in smoke.run([c for c in smoke.CHECKS if c[0] in ("1 environment", "5 simulation")]):
        assert ok, f"{name}: {detail}"


@pytest.mark.skipif(not HAVE_DATA, reason="needs configs/paths.local.yaml and the local dataset")
def test_all_checks_pass_on_local_data():
    for name, ok, detail, _ in smoke.run():
        assert ok, f"{name}: {detail}"
