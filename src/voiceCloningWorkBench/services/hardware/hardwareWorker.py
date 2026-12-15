"""Background thread for hardware detection: importing PyTorch takes seconds."""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal

from voiceCloningWorkBench.models.hardware import (
    ComputeDevice,
    DeviceKind,
    HardwareInfo,
    cpuDeviceId,
)
from voiceCloningWorkBench.services.hardware import hardwareService

logger = logging.getLogger(__name__)


class HardwareWorker(QThread):
    # A HardwareInfo.
    detected = Signal(object)

    def __init__(
        self,
        detector: Callable[[], HardwareInfo] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        # Looked up now rather than at import, so tests can substitute it.
        self.detector = detector or hardwareService.detectHardware

    def run(self) -> None:
        try:
            info = self.detector()
        except Exception:  # noqa: BLE001 - a thread must not die silently
            logger.exception("Hardware detection failed")
            name = "Unknown processor"
            info = HardwareInfo(
                cpuName=name,
                cpuCores=1,
                devices=(ComputeDevice(cpuDeviceId, DeviceKind.cpu, name),),
                notes=("Hardware detection failed; see the log file for details.",),
            )
        self.detected.emit(info)
