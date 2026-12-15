"""The thread that trains voices and speaks with them.

Loading a model takes from seconds to minutes and holds gigabytes, so it is
done once, on one long-lived thread, and kept there for the next job. Jobs run
one at a time: the controller refuses a second while the first is running.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.voiceProfile import SynthesisRequest, TrainingRequest
from voiceCloningWorkBench.services.cloning.jobContext import JobCancelledError, JobContext
from voiceCloningWorkBench.services.cloning.voiceCloningService import (
    EngineNotReadyError,
    VoiceCloningService,
)
from voiceCloningWorkBench.services.translationService import tr, trNoop

logger = logging.getLogger(__name__)

trainingJob = "training"
synthesisJob = "synthesis"
failureTitles = {trainingJob: trNoop("Training Failed"), synthesisJob: trNoop("Speaking Failed")}


def describeFailure(exc: BaseException) -> str:
    text = str(exc) or type(exc).__name__
    if "out of memory" in text.lower():
        return tr(
            "The GPU ran out of memory. Close other programs that use the GPU, or choose "
            "the CPU on the Choose Model tab, and try again."
        )
    if isinstance(exc, ModuleNotFoundError) and exc.name:
        # Often one language's extra, e.g. pypinyin for Chinese with XTTS-v2.
        package = exc.name.split(".")[0]
        return tr(
            "The model needs the Python package '{package}', which is not installed. "
            "Some languages need an extra package of their own. In a terminal, in the "
            "project folder with the environment activated, run:\n\npip install {package}\n\n"
            "Then try again."
        ).format(package=package)
    if isinstance(exc, ImportError):
        return tr(
            "A package the model needs is missing or broken: {reason}\n\n"
            "Reinstalling the model package usually fixes this. The details are in the "
            "log file:\n{path}"
        ).format(reason=text, path=appConfig.logFile)
    return tr("{error}: {reason}\n\nThe details are in the log file:\n{path}").format(
        error=type(exc).__name__, reason=text, path=appConfig.logFile
    )


class VoiceJobWorker(QObject):
    """Lives on the job thread; every slot runs there."""

    # kind, percent (-1 when unknown), message
    progressed = Signal(str, int, str)
    trainingFinished = Signal(object)
    synthesisFinished = Signal(str)
    # kind, title, message
    jobFailed = Signal(str, str, str)
    jobCancelled = Signal(str)

    def __init__(self, service: VoiceCloningService, cancelEvent: threading.Event) -> None:
        super().__init__()
        self.service = service
        self.cancelEvent = cancelEvent

    @Slot(object)
    def train(self, request: TrainingRequest) -> None:
        self.runJob(
            trainingJob,
            lambda context: self.trainingFinished.emit(self.service.train(request, context)),
        )

    @Slot(object)
    def synthesize(self, request: SynthesisRequest) -> None:
        self.runJob(
            synthesisJob,
            lambda context: self.synthesisFinished.emit(
                str(self.service.synthesize(request, context))
            ),
        )

    def runJob(self, kind: str, job: Callable[[JobContext], None]) -> None:
        context = JobContext(
            lambda message, percent: self.progressed.emit(kind, percent, message),
            self.cancelEvent,
        )
        try:
            job(context)
        except JobCancelledError:
            self.jobCancelled.emit(kind)
        except (EngineNotReadyError, ValueError) as exc:
            self.jobFailed.emit(kind, tr(failureTitles[kind]), str(exc))
        except Exception as exc:  # noqa: BLE001 - every failure must reach the user
            logger.exception("Voice job %s failed", kind)
            self.jobFailed.emit(kind, tr(failureTitles[kind]), describeFailure(exc))


class VoiceJobController(QObject):
    """Lives on the interface thread and hands jobs to the worker."""

    progressed = Signal(str, int, str)
    trainingFinished = Signal(object)
    synthesisFinished = Signal(str)
    jobFailed = Signal(str, str, str)
    jobCancelled = Signal(str)
    busyChanged = Signal(bool)
    # Internal: queued across to the worker's thread.
    trainRequested = Signal(object)
    synthesisRequested = Signal(object)

    def __init__(self, service: VoiceCloningService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self.cancelEvent = threading.Event()
        self.thread: QThread | None = None
        self.worker: VoiceJobWorker | None = None
        self.busy = False

    def ensureThread(self) -> None:
        # Started on first use, so a window that never trains never has it.
        if self.thread is not None:
            return
        self.thread = QThread()
        self.thread.setObjectName("voiceJobThread")
        self.worker = VoiceJobWorker(self.service, self.cancelEvent)
        self.worker.moveToThread(self.thread)
        self.trainRequested.connect(self.worker.train)
        self.synthesisRequested.connect(self.worker.synthesize)
        self.worker.progressed.connect(self.onProgressed)
        self.worker.trainingFinished.connect(self.onTrainingFinished)
        self.worker.synthesisFinished.connect(self.onSynthesisFinished)
        self.worker.jobFailed.connect(self.onJobFailed)
        self.worker.jobCancelled.connect(self.onJobCancelled)
        self.thread.start()

    def isBusy(self) -> bool:
        return self.busy

    def startTraining(self, request: TrainingRequest) -> bool:
        if not self.begin():
            return False
        self.trainRequested.emit(request)
        return True

    def startSynthesis(self, request: SynthesisRequest) -> bool:
        if not self.begin():
            return False
        self.synthesisRequested.emit(request)
        return True

    def cancel(self) -> None:
        """Takes effect at the job's next checkpoint, not mid-download."""
        self.cancelEvent.set()

    def begin(self) -> bool:
        if self.busy:
            return False
        self.ensureThread()
        self.cancelEvent.clear()
        self.setBusy(True)
        return True

    def setBusy(self, busy: bool) -> None:
        self.busy = busy
        self.busyChanged.emit(busy)

    @Slot(str, int, str)
    def onProgressed(self, kind: str, percent: int, message: str) -> None:
        self.progressed.emit(kind, percent, message)

    @Slot(object)
    def onTrainingFinished(self, profile: object) -> None:
        self.setBusy(False)
        self.trainingFinished.emit(profile)

    @Slot(str)
    def onSynthesisFinished(self, path: str) -> None:
        self.setBusy(False)
        self.synthesisFinished.emit(path)

    @Slot(str, str, str)
    def onJobFailed(self, kind: str, title: str, message: str) -> None:
        self.setBusy(False)
        self.jobFailed.emit(kind, title, message)

    @Slot(str)
    def onJobCancelled(self, kind: str) -> None:
        self.setBusy(False)
        self.jobCancelled.emit(kind)

    def shutdown(self, waitMs: int) -> bool:
        """Stop the thread. False when a job was still running after waitMs."""
        if self.thread is None:
            return True
        self.cancelEvent.set()
        self.thread.quit()
        if not self.thread.wait(waitMs):
            logger.warning("Voice job still running after %d ms", waitMs)
            return False
        self.thread = None
        self.worker = None
        return True
