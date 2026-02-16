from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


TASKS_PATH = Path(__file__).resolve().parents[1] / "apps" / "worker" / "app" / "tasks.py"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _load_module():
    spec = importlib.util.spec_from_file_location("worker_tasks", TASKS_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load worker tasks module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dinner_generate_attempt_task_returns_counts(monkeypatch) -> None:
    module = _load_module()
    monkeypatch.setattr(module, "_run_http_job", lambda *_args, **_kwargs: {"processed": 2, "status": "ok"})
    result = module.dinner_generate_attempt()
    assert result["status"] == "ok"
    assert result["processed"] == 2


def test_dinner_finalize_window_task_returns_counts(monkeypatch) -> None:
    module = _load_module()
    monkeypatch.setattr(module, "_run_http_job", lambda *_args, **_kwargs: {"processed": 1, "status": "ok"})
    result = module.dinner_finalize_window()
    assert result["status"] == "ok"
    assert result["processed"] == 1


def test_dinner_cutoff_enforcer_task_returns_counts(monkeypatch) -> None:
    module = _load_module()
    monkeypatch.setattr(module, "_run_http_job", lambda *_args, **_kwargs: {"processed": 3, "status": "ok"})
    result = module.dinner_cutoff_enforcer()
    assert result["status"] == "ok"
    assert result["processed"] == 3
