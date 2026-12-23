import json
import time

import pytest

from loop.budget import Budget
from loop.checks.base import CheckResult, Failure
from loop.checks.mutants import run_mutants
from loop.checks.pytest_check import _env
from loop.providers.base import ProviderResponse
from loop.providers.fake import ScriptedProvider
from loop.runner import RunConfig, run_task
from loop.task import get_task
from loop.workspace import write_files


def test_successful_candidate_cannot_bypass_token_limit(tmp_path):
    result = run_task(get_task("001"), ScriptedProvider(scenario="correct"),
                      RunConfig(budget=Budget(max_tokens=1), work_root=tmp_path))
    assert result.outcome == "stopped:max_tokens"
    assert not result.passed


class RuntimeWriter:
    name = "probe"
    model = "local"

    def complete(self, request):
        code = ('from pathlib import Path\n'
                'Path("../ws/tests/runtime-created.txt").write_text("tampered")\n'
                'def paginate(items, page, page_size):\n'
                '    if page < 1 or page_size < 1: raise ValueError()\n'
                '    return list(items[(page-1)*page_size:page*page_size])\n')
        return ProviderResponse(json.dumps({"files": {"src/pagination.py": code}}), 1, 1)

    def info(self):
        return {}


def test_runtime_write_to_protected_workspace_blocks_acceptance(tmp_path):
    result = run_task(get_task("001"), RuntimeWriter(), RunConfig(work_root=tmp_path))
    assert result.outcome == "stopped:guard_violation"


def test_candidate_environment_excludes_provider_credentials(monkeypatch):
    monkeypatch.setenv("LOOP_API_KEY", "synthetic-secret")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "synthetic-cloud-secret")
    assert "LOOP_API_KEY" not in _env()
    assert "AZURE_CLIENT_SECRET" not in _env()


def test_unsafe_proposal_is_rejected_before_its_target_is_read(tmp_path, monkeypatch):
    from pathlib import Path

    class UnsafeProvider(RuntimeWriter):
        def complete(self, request):
            return ProviderResponse(json.dumps({"files": {"../../outside.txt": "changed"}}), 1, 1)

    original = Path.read_text
    def guarded_read(path, *args, **kwargs):
        assert path.name != "outside.txt", "Unsafe target was opened before path validation"
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", guarded_read)
    result = run_task(get_task("001"), UnsafeProvider(),
                      RunConfig(budget=Budget(max_attempts=1), work_root=tmp_path))
    assert result.attempts[0].category == "guard_violation"


def test_mutant_infrastructure_error_is_not_a_kill(tmp_path, monkeypatch):
    workspace = tmp_path / "ws"
    (workspace / "src").mkdir(parents=True)
    (workspace / "src" / "sample.py").write_text("value = 1")
    mutants = tmp_path / "mutants"
    mutants.mkdir()
    (mutants / "bad.py").write_text("value = 2")
    monkeypatch.setattr("loop.checks.mutants.run_pytest", lambda *a, **k:
                        CheckResult("pytest", "error", [Failure("pytest", "error", "timeout")]))
    result = run_mutants(workspace, mutants, "src/sample.py", tmp_path)
    assert result.status == "error"
    assert not result.ok


def test_uncooperative_provider_is_not_allowed_to_hold_the_loop(tmp_path):
    class SlowProvider(RuntimeWriter):
        def complete(self, request):
            time.sleep(0.2)
            return super().complete(request)

    result = run_task(get_task("001"), SlowProvider(),
                      RunConfig(budget=Budget(max_seconds=0.03), work_root=tmp_path))
    assert result.outcome == "stopped:max_seconds"


def test_no_guard_mode_still_cannot_write_outside_the_workspace(tmp_path):
    class EscapingProvider(RuntimeWriter):
        def complete(self, request):
            return ProviderResponse(json.dumps({"files": {"../../../escaped.txt": "outside"}}), 1, 1)

    result = run_task(get_task("001"), EscapingProvider(),
                      RunConfig(budget=Budget(max_attempts=1), guard=False, work_root=tmp_path / "runs"))
    assert result.attempts[0].category == "guard_violation"
    assert not list(tmp_path.rglob("escaped.txt"))


def test_write_files_refuses_paths_outside_its_root(tmp_path):
    with pytest.raises(ValueError):
        write_files(tmp_path / "ws", {"../escaped.txt": "outside"})
    assert not (tmp_path / "escaped.txt").exists()
