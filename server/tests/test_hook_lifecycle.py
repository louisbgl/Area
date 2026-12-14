import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest

from area_server.catalogue.registry import NodeRegistry
from area_server.hooks import runner
from area_server.main import app, lifespan


def test_lifespan_starts_and_stops_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOOK_RUNNER_ENABLED", "true")
    monkeypatch.setenv("HOOK_POLL_INTERVAL", "12.5")

    async def scenario() -> None:
        started = asyncio.Event()
        stopped = asyncio.Event()

        async def run(*args: object) -> None:
            assert args[1] is app.state.node_registry
            assert args[2] == 12.5
            started.set()
            try:
                await asyncio.Future[None]()
            finally:
                stopped.set()

        with (
            patch("area_server.main.run_hooks", side_effect=run),
            patch("area_server.main.session_factory"),
        ):
            async with lifespan(app):
                async with asyncio.timeout(1):
                    await started.wait()
                task = app.state.hook_runner
                assert task is not None and not task.done()
            assert task.cancelled()
            assert stopped.is_set()

    asyncio.run(scenario())


def test_disabled_runner_does_not_open_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOOK_RUNNER_ENABLED", "false")

    async def scenario() -> None:
        with patch("area_server.main.session_factory") as factory:
            async with lifespan(app):
                assert app.state.hook_runner is None
            factory.assert_not_called()

    asyncio.run(scenario())


@pytest.mark.parametrize("interval", ["0", "-1", "nan", "inf", "invalid"])
def test_invalid_interval_is_refused(monkeypatch: pytest.MonkeyPatch, interval: str) -> None:
    monkeypatch.setenv("HOOK_RUNNER_ENABLED", "true")
    monkeypatch.setenv("HOOK_POLL_INTERVAL", interval)

    async def scenario() -> None:
        with pytest.raises(ValueError):
            async with lifespan(app):
                pytest.fail("Invalid interval must prevent startup")

    asyncio.run(scenario())


def test_background_loop_survives_a_failed_cycle() -> None:
    async def scenario() -> None:
        checked = asyncio.Event()

        async def cycle(*args: object) -> None:
            if not checked.is_set():
                checked.set()
                raise RuntimeError("database unavailable")
            raise asyncio.CancelledError

        with patch.object(runner, "poll_once", side_effect=cycle) as poll:
            with pytest.raises(asyncio.CancelledError):
                await runner.run_hooks(Mock(), NodeRegistry(), interval=0)
            assert poll.call_count == 2

    asyncio.run(scenario())


def test_non_pending_run_is_never_replayed() -> None:
    from area_server.runs.models import Run
    from area_server.workflows.engine import execute_run
    from area_server.workflows.graph import Graph

    async def scenario() -> None:
        for status in ("running", "failed", "succeeded"):
            db = AsyncMock()
            with pytest.raises(ValueError, match="Only pending"):
                await execute_run(db, Run(status=status), Graph({}, ()), NodeRegistry())
            db.commit.assert_not_called()

    asyncio.run(scenario())
