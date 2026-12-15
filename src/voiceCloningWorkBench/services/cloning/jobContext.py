"""How a long job reports progress and learns it has been cancelled.

Plain Python, so services and engines can be tested without threads or Qt.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)

# percent is 0-100, or -1 when the step's length is unknown.
Reporter = Callable[[str, int], None]
indeterminate = -1


class JobCancelledError(Exception):
    """Raised at the next checkpoint after the user pressed Cancel."""


class JobContext:
    def __init__(
        self,
        reporter: Reporter | None = None,
        cancelEvent: threading.Event | None = None,
    ) -> None:
        self.reporter = reporter
        self.cancelEvent = cancelEvent or threading.Event()

    def report(self, message: str, percent: int = indeterminate) -> None:
        logger.info("%s", message)
        if self.reporter is not None:
            self.reporter(message, percent)

    def isCancelled(self) -> bool:
        return self.cancelEvent.is_set()

    def checkCancelled(self) -> None:
        if self.isCancelled():
            raise JobCancelledError()
