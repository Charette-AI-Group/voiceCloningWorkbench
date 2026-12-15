"""Run a short blocking call (file I/O) off the interface thread.

The callbacks run back on the thread that started the task, so they may touch
widgets. Results travel through a QObject that lives on that thread: a signal
connected to a plain Python callable has no thread of its own to be queued to.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

logger = logging.getLogger(__name__)

# Tasks stay referenced until they report back, or Python could collect the
# relay while the pool still holds the runnable.
activeTasks: set[BackgroundTask] = set()


class TaskRelay(QObject):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        task: BackgroundTask,
        onSuccess: Callable[[Any], None] | None,
        onFailure: Callable[[str], None] | None,
    ) -> None:
        super().__init__()
        self.task = task
        self.onSuccess = onSuccess
        self.onFailure = onFailure
        self.succeeded.connect(self.deliverSuccess)
        self.failed.connect(self.deliverFailure)

    @Slot(object)
    def deliverSuccess(self, result: object) -> None:
        activeTasks.discard(self.task)
        if self.onSuccess is not None:
            self.onSuccess(result)

    @Slot(str)
    def deliverFailure(self, message: str) -> None:
        activeTasks.discard(self.task)
        if self.onFailure is not None:
            self.onFailure(message)


class BackgroundTask(QRunnable):
    def __init__(
        self,
        function: Callable[..., Any],
        args: tuple[Any, ...],
        onSuccess: Callable[[Any], None] | None,
        onFailure: Callable[[str], None] | None,
    ) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.function = function
        self.args = args
        self.relay = TaskRelay(self, onSuccess, onFailure)

    def run(self) -> None:
        try:
            result = self.function(*self.args)
        except Exception as exc:  # noqa: BLE001 - reported, not swallowed
            logger.exception("Background task %s failed", self.function.__name__)
            self.relay.failed.emit(str(exc) or type(exc).__name__)
            return
        self.relay.succeeded.emit(result)


def runInBackground(
    function: Callable[..., Any],
    *args: Any,
    onSuccess: Callable[[Any], None] | None = None,
    onFailure: Callable[[str], None] | None = None,
) -> BackgroundTask:
    task = BackgroundTask(function, args, onSuccess, onFailure)
    activeTasks.add(task)
    QThreadPool.globalInstance().start(task)
    return task
