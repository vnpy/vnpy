import importlib
import io
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
from loguru import logger as root_logger

alpha_logger_module: ModuleType = importlib.import_module("vnpy.alpha.logger")


def test_reload_with_stdout_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reloading alpha logger with sys.stdout=None should not crash."""
    captured: io.StringIO = io.StringIO()
    sink_id: int = root_logger.add(captured, format="{message}")
    try:
        monkeypatch.setattr(sys, "stdout", None)
        reloaded = importlib.reload(alpha_logger_module)

        assert reloaded._handler_id is None
        reloaded.logger.info("alpha headless message")
        assert "alpha headless message" in captured.getvalue()
    finally:
        monkeypatch.undo()
        root_logger.remove(sink_id)
        importlib.reload(alpha_logger_module)


def test_fresh_import_with_stdout_none() -> None:
    """Freshly importing vnpy.alpha.logger with sys.stdout=None should succeed."""
    assert alpha_logger_module.__file__ is not None
    module_path: str = str(Path(alpha_logger_module.__file__).resolve())
    code = (
        "import importlib.util, sys\n"
        "sys.stdout = None\n"
        f"spec = importlib.util.spec_from_file_location('alpha_logger_test', {module_path!r})\n"
        "assert spec is not None and spec.loader is not None\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "assert mod._handler_id is None\n"
        "mod.logger.info('headless import ok')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_preserves_existing_sinks_and_scopes_alpha_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reloading alpha logger must preserve pre-existing sinks and scope stdout output."""
    existing_sink_buf: io.StringIO = io.StringIO()
    fake_stdout: io.StringIO = io.StringIO()

    root_logger.configure(extra={"gateway_name": "Logger"})
    existing_sink_id: int = root_logger.add(
        existing_sink_buf,
        format="{extra[gateway_name]} | {message}",
    )
    try:
        monkeypatch.setattr(sys, "stdout", fake_stdout)
        reloaded = importlib.reload(alpha_logger_module)

        assert reloaded._handler_id is not None

        # Pre-existing sink remains active for both root and alpha logs
        root_logger.info("trader message")
        reloaded.logger.info("alpha message")

        existing_output: str = existing_sink_buf.getvalue()
        assert "Logger | trader message" in existing_output
        assert "Logger | alpha message" in existing_output

        # Alpha stdout sink only receives alpha-bound records
        stdout_output: str = fake_stdout.getvalue()
        assert "alpha message" in stdout_output
        assert "trader message" not in stdout_output
    finally:
        monkeypatch.undo()
        root_logger.remove(existing_sink_id)
        importlib.reload(alpha_logger_module)


def test_reload_does_not_duplicate_alpha_stdout_handler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Repeatedly reloading alpha logger should replace its own sink without duplicates."""
    fake_stdout: io.StringIO = io.StringIO()
    try:
        monkeypatch.setattr(sys, "stdout", fake_stdout)
        importlib.reload(alpha_logger_module)
        reloaded = importlib.reload(alpha_logger_module)

        reloaded.logger.info("single emission")
        assert fake_stdout.getvalue().count("single emission") == 1
    finally:
        monkeypatch.undo()
        importlib.reload(alpha_logger_module)
