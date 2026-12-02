"""Bộ chạy: chạy lần chạy trên pool tính toán, ghi kết quả (architecture 4.3, 7.4, 7.5).

Một lần chạy tại một thời điểm (semaphore 1); các tổ hợp của nó chạy song song trên pool.
Kết quả chỉ ghi trong một giao dịch ở cuối, nên lần chạy lỗi không để lại kết quả dở.
"""

from __future__ import annotations

import asyncio
import json
import logging
import multiprocessing
import time
from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from datetime import datetime

from rulegap.app import codec
from rulegap.app.engine_port import EnginePort
from rulegap.domain.scan import ComboOutcome
from rulegap.domain.schema import Combo, RuleDoc
from rulegap.engine.config import ScanConfig
from rulegap.engine.types import Capability
from rulegap.settings import Settings
from rulegap.storage.db import Database
from rulegap.storage.models import RegressionCaseRow
from rulegap.storage.repos import rulesets, runs, versions

log = logging.getLogger("rulegap.runner")


@dataclass(frozen=True)
class _Job:
    run_id: int
    ruleset_id: int
    version_id: int
    rules: tuple[RuleDoc, ...]
    combos: tuple[Combo, ...]
    capabilities: frozenset[Capability]
    config: ScanConfig


def _process_pool(workers: int) -> Executor:
    # forkserver: tiến trình web có luồng, fork trực tiếp dễ treo khóa. Windows không có
    # forkserver nên dùng spawn (cũng không fork).
    method = "forkserver" if "forkserver" in multiprocessing.get_all_start_methods() else "spawn"
    return ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context(method))


class Runner:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        engine: EnginePort,
        now: Callable[[], datetime],
        executor_factory: Callable[[int], Executor] = _process_pool,
    ):
        self._db = db
        self._settings = settings
        self._engine = engine
        self._now = now
        self._factory = executor_factory
        self._pool: Executor | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._sem: asyncio.Semaphore | None = None
        self._pending: set[asyncio.Future[None]] = set()

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._sem = asyncio.Semaphore(1)
        self._pool = self._factory(self._settings.pool_workers)

    async def stop(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)
            self._pool = None

    def submit(self, run_id: int) -> None:
        """Gọi được từ vòng sự kiện hoặc từ luồng của route đồng bộ."""
        if self._loop is None:
            raise RuntimeError("runner chưa khởi động")
        future = asyncio.run_coroutine_threadsafe(self._execute(run_id), self._loop)
        wrapped = asyncio.wrap_future(future, loop=self._loop)
        self._loop.call_soon_threadsafe(self._track, wrapped)

    def _track(self, future: asyncio.Future[None]) -> None:
        self._pending.add(future)
        future.add_done_callback(self._pending.discard)

    async def wait_idle(self) -> None:
        """Chờ mọi lần chạy đã gửi xong (dùng cho test và lúc dừng)."""
        await asyncio.sleep(0)
        while self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)
            await asyncio.sleep(0)

    def healthy(self) -> bool:
        """Pool chưa hỏng và các tiến trình con còn sống; không gửi việc vào pool (9.2)."""
        pool = self._pool
        if pool is None:
            return False
        if not isinstance(pool, ProcessPoolExecutor):
            return True
        # shortcut: Python 3.12 không có API công khai cho hai thông tin này.
        if getattr(pool, "_broken", False):
            return False
        processes = getattr(pool, "_processes", None) or {}
        return all(p.is_alive() for p in processes.values())

    async def _execute(self, run_id: int) -> None:
        assert self._sem is not None
        async with self._sem:
            job = self._claim(run_id)
            if job is None:
                return
            started = time.monotonic()
            try:
                outcomes = await asyncio.wait_for(
                    self._scan(job), timeout=self._settings.run_timeout_seconds
                )
                self._save(job, outcomes)
            except Exception as err:  # biên của lần chạy: mọi lỗi thành failed (CONVENTION 4.4)
                self._fail(job, err)
                return
            self._log(job, started)

    def _claim(self, run_id: int) -> _Job | None:
        with self._db.immediate() as session:
            run = runs.get(session, run_id)
            if run is None or run.status != "queued":
                return None
            version = versions.get_version(session, run.version_id)
            assert version is not None
            rules = codec.rule_docs(versions.rules_of(session, version.id))
            runs.mark_running(session, run_id, self._now())
            return _Job(
                run_id=run_id,
                ruleset_id=version.ruleset_id,
                version_id=version.id,
                rules=rules,
                combos=tuple(codec.combo_from(c) for c in run.combos),
                capabilities=codec.capabilities_from(run.capabilities),
                config=codec.config_from(run.scan_config),
            )

    async def _scan(self, job: _Job) -> tuple[ComboOutcome, ...]:
        assert self._loop is not None and self._pool is not None
        scan = self._engine.scan_combo
        futures = [
            self._loop.run_in_executor(
                self._pool, scan, job.rules, combo, job.capabilities, job.config
            )
            for combo in job.combos
        ]
        # gather giữ thứ tự gửi, nên kết quả gộp theo combo_index (architecture 7.5).
        return tuple(await asyncio.gather(*futures))

    def _save(self, job: _Job, outcomes: tuple[ComboOutcome, ...]) -> None:
        combo_rows, journey_rows = codec.result_rows(outcomes)
        cases = [
            RegressionCaseRow(
                ruleset_id=job.ruleset_id,
                source_run_id=job.run_id,
                combo=codec.combo_json(outcomes[gap.combo_index].combo),
                steps=[codec.action_json(a) for a in outcomes[gap.combo_index].search.steps],
                loss=gap.loss,
            )
            for gap in self._engine.find_gaps(outcomes)
        ]
        with self._db.immediate() as session:
            runs.save_results(session, job.run_id, combo_rows, journey_rows, self._now())
            # F9.1: mỗi lỗ hổng thành một ca hồi quy của bộ luật.
            runs.add_regression_cases(session, cases)

    def _fail(self, job: _Job, err: Exception) -> None:
        reason = "quá thời gian" if isinstance(err, TimeoutError) else type(err).__name__
        log.warning(json.dumps({"event": "run_failed", "run_id": job.run_id, "error": reason}))
        with self._db.session() as session:
            runs.mark_failed(session, job.run_id, reason, self._now())
        if isinstance(err, TimeoutError | BrokenProcessPool):
            self._reset_pool()

    def _reset_pool(self) -> None:
        """Tổ hợp quá giờ vẫn chiếm tiến trình con: dừng chúng và tạo pool mới."""
        pool = self._pool
        if isinstance(pool, ProcessPoolExecutor):
            for process in (getattr(pool, "_processes", None) or {}).values():
                process.terminate()
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)
        self._pool = self._factory(self._settings.pool_workers)

    def _log(self, job: _Job, started: float) -> None:
        """N6.1: một dòng mỗi lần chạy, không có văn bản gốc."""
        with self._db.session() as session:
            ruleset = rulesets.get_ruleset(session, job.ruleset_id)
            is_sample = bool(ruleset and ruleset.is_sample)
        log.info(
            json.dumps(
                {
                    "event": "run_done",
                    "run_id": job.run_id,
                    "ruleset_id": job.ruleset_id,
                    "version_id": job.version_id,
                    "sample": is_sample,
                    "engine_version": self._settings.engine_version,
                    "engine_mode": self._engine.mode.value,
                    "scan_config": job.config.name,
                    "ai_model": self._settings.ai_model,
                    "combos": len(job.combos),
                    "duration_ms": int((time.monotonic() - started) * 1000),
                }
            )
        )
