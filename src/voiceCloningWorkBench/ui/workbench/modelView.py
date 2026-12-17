"""Step 2: choose the AI model, and the CPU or GPU it runs on."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QPalette, QShowEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench.models.hardware import ComputeDevice, HardwareInfo, cpuDeviceId
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.engines import engineRegistry, modelCache
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.hardware.hardwareService import (
    describeDevice,
    torchInstallCommand,
)
from voiceCloningWorkBench.services.hardware.hardwareWorker import HardwareWorker
from voiceCloningWorkBench.services.recording.recordingService import formatDuration
from voiceCloningWorkBench.services.translationService import tr
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView
from voiceCloningWorkBench.ui.workbench.torchBanner import TorchBanner

detectionWaitMs = 10000


class ModelView(ReportingView):
    # Model, device or licence agreement changed.
    selectionChanged = Signal()
    # The user confirmed installing a model, or PyTorch: its name and its pip
    # command. The window closes the app and opens the terminal that runs it.
    installRequested = Signal(str, str)

    def __init__(
        self,
        engines: Sequence[VoiceEngine],
        detector: Callable[[], HardwareInfo] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.engines = list(engines)
        self.detector = detector
        self.hardware: HardwareInfo | None = None
        self.hardwareWorker: HardwareWorker | None = None
        self.deviceButtons: dict[str, QRadioButton] = {}
        # What Install PyTorch runs, once detection has said what this computer needs.
        self.torchCommand: str | None = None

        layout = QVBoxLayout(self)
        # Above the models while PyTorch is missing: it comes before every one of them.
        self.torchBanner = TorchBanner()
        self.torchBanner.setVisible(False)
        layout.addWidget(self.torchBanner)
        layout.addWidget(self.buildModelGroup(), 3)
        layout.addWidget(self.buildHardwareGroup(), 2)
        self.connectSignals()
        self.fillEngines()

    # Building ------------------------------------------------------------

    def buildModelGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Voice Model"))
        layout = QHBoxLayout(group)
        self.engineList = QListWidget()
        self.engineList.setObjectName("engineList")
        self.engineList.setMaximumWidth(320)
        layout.addWidget(self.engineList)

        details = QVBoxLayout()
        self.engineTitle = QLabel()
        titleFont = self.engineTitle.font()
        titleFont.setPointSizeF(titleFont.pointSizeF() * 1.3)
        titleFont.setBold(True)
        self.engineTitle.setFont(titleFont)
        details.addWidget(self.engineTitle)
        self.engineSummary = self.wrappingLabel()
        details.addWidget(self.engineSummary)

        form = QFormLayout()
        self.languagesLabel = self.wrappingLabel()
        self.recordingNeedsLabel = self.wrappingLabel()
        self.licenseLabel = self.wrappingLabel()
        self.licenseLabel.setOpenExternalLinks(True)
        self.statusLabel = self.wrappingLabel()
        self.statusLabel.setObjectName("engineStatusLabel")
        form.addRow(tr("Languages"), self.languagesLabel)
        form.addRow(tr("Recording"), self.recordingNeedsLabel)
        form.addRow(tr("License"), self.licenseLabel)
        form.addRow(tr("Status"), self.statusLabel)
        details.addLayout(form)

        self.installPanel = self.buildInstallPanel()
        details.addWidget(self.installPanel)
        self.installNoteLabel = self.wrappingLabel()
        details.addWidget(self.installNoteLabel)

        self.licenseCheck = QCheckBox(tr("I Agree To This Model's License"))
        self.licenseCheck.setObjectName("licenseCheck")
        details.addWidget(self.licenseCheck)
        details.addStretch()
        layout.addLayout(details, 1)
        return group

    def buildInstallPanel(self) -> QWidget:
        """The Install Model button, with what it runs and what will happen."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        buttonRow = QHBoxLayout()
        # Before Install Model, which waits for it: the two read left to right in order.
        self.installTorchFirstButton = QPushButton(tr("Install PyTorch"))
        self.installTorchFirstButton.setObjectName("installTorchFirstButton")
        self.installTorchFirstButton.setVisible(False)
        buttonRow.addWidget(self.installTorchFirstButton)
        self.installButton = QPushButton(tr("Install Model"))
        self.installButton.setObjectName("installButton")
        buttonRow.addWidget(self.installButton)
        buttonRow.addStretch()
        layout.addLayout(buttonRow)
        # Selectable, so the command can still be copied to run by hand.
        self.installExplanationLabel = self.wrappingLabel()
        self.installExplanationLabel.setObjectName("installExplanationLabel")
        self.installExplanationLabel.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.installExplanationLabel)
        return panel

    def buildHardwareGroup(self) -> QGroupBox:
        group = QGroupBox(tr("Hardware For Training And Speaking"))
        layout = QVBoxLayout(group)
        form = QFormLayout()
        self.cpuLabel = self.wrappingLabel(tr("Detecting..."))
        self.torchLabel = self.wrappingLabel(tr("Detecting..."))
        form.addRow(tr("Processor"), self.cpuLabel)
        form.addRow("PyTorch", self.torchLabel)
        layout.addLayout(form)

        layout.addWidget(QLabel(tr("Run The Model On")))
        self.deviceGroup = QButtonGroup(self)
        self.deviceLayout = QVBoxLayout()
        layout.addLayout(self.deviceLayout)
        self.hardwareNotesLabel = self.wrappingLabel()
        self.hardwareNotesLabel.setObjectName("hardwareNotesLabel")
        layout.addWidget(self.hardwareNotesLabel)

        buttonRow = QHBoxLayout()
        # Shown once detection finds a PyTorch that cannot use the GPU. A missing
        # PyTorch is the banner's business, at the top of the tab.
        self.installTorchButton = QPushButton(tr("Install PyTorch"))
        self.installTorchButton.setObjectName("installTorchButton")
        self.installTorchButton.setVisible(False)
        buttonRow.addWidget(self.installTorchButton)
        self.detectButton = QPushButton(tr("Detect Again"))
        self.detectButton.setObjectName("detectButton")
        buttonRow.addWidget(self.detectButton)
        buttonRow.addStretch()
        layout.addLayout(buttonRow)
        layout.addStretch()
        return group

    def wrappingLabel(self, text: str = "") -> QLabel:
        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        return label

    def connectSignals(self) -> None:
        self.engineList.currentRowChanged.connect(self.onEngineChanged)
        self.licenseCheck.toggled.connect(self.onLicenseToggled)
        self.installButton.clicked.connect(self.onInstallClicked)
        self.installTorchButton.clicked.connect(self.onInstallTorchClicked)
        self.installTorchFirstButton.clicked.connect(self.onInstallTorchClicked)
        self.torchBanner.installClicked.connect(self.onInstallTorchClicked)
        self.detectButton.clicked.connect(self.startDetection)
        self.deviceGroup.buttonToggled.connect(self.onDeviceToggled)

    # Models --------------------------------------------------------------

    def fillEngines(self) -> None:
        savedId = workbenchSettings.loadEngineId()
        self.engineList.blockSignals(True)
        for engine in self.engines:
            installed = tr("Installed") if engine.isInstalled() else tr("Not Installed")
            item = QListWidgetItem(f"{engine.info.displayName}\n{installed}")
            item.setData(Qt.ItemDataRole.UserRole, engine.info.engineId)
            if self.installFirst(engine):
                # Grey, but still selectable, so its details and the reason can be read.
                item.setForeground(
                    self.palette().brush(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
                )
            self.engineList.addItem(item)
        ids = [engine.info.engineId for engine in self.engines]
        self.engineList.setCurrentRow(ids.index(savedId) if savedId in ids else 0)
        self.engineList.blockSignals(False)
        self.showEngine(self.selectedEngine())

    def installFirst(self, engine: VoiceEngine) -> VoiceEngine | None:
        """The model to install before this one, if this one is not installed yet."""
        if not [module for module in engine.missingModules() if module != "torch"]:
            return None
        return engineRegistry.installFirst(engine, self.engines)

    def selectedEngine(self) -> VoiceEngine:
        return self.engines[max(0, self.engineList.currentRow())]

    def showEvent(self, event: QShowEvent) -> None:
        # A model used for the first time since this tab was last shown is now downloaded.
        super().showEvent(event)
        if self.engines:
            self.showInstallState(self.selectedEngine())

    def onEngineChanged(self) -> None:
        engine = self.selectedEngine()
        workbenchSettings.saveEngineId(engine.info.engineId)
        self.showEngine(engine)
        self.reportStatus(tr("{model} selected.").format(model=engine.info.displayName))
        self.selectionChanged.emit()

    def showEngine(self, engine: VoiceEngine) -> None:
        info = engine.info
        self.engineTitle.setText(info.displayName)
        self.engineSummary.setText(tr(info.summary))
        self.languagesLabel.setText(", ".join(tr(name) for _code, name in info.languages))
        self.recordingNeedsLabel.setText(
            tr("At least {minimum}, best with {recommended} or more. {note}").format(
                minimum=formatDuration(info.minSeconds),
                recommended=formatDuration(info.recommendedSeconds),
                note=tr(info.referenceNote),
            )
        )
        self.licenseLabel.setText(
            f'<a href="{escape(info.licenseUrl)}">{escape(tr(info.licenseName))}</a>'
        )
        self.showInstallState(engine)
        self.installNoteLabel.setText(tr(info.installNote) if info.installNote else "")
        self.installNoteLabel.setVisible(bool(info.installNote))
        self.licenseCheck.blockSignals(True)
        self.licenseCheck.setVisible(info.requiresLicenseAgreement)
        self.licenseCheck.setChecked(workbenchSettings.isLicenseAccepted(info.engineId))
        self.licenseCheck.blockSignals(False)

    def showInstallState(self, engine: VoiceEngine) -> None:
        """Status line, and the Install Model button where installing would help."""
        info = engine.info
        missing = engine.missingModules()
        setupProblem = engine.setupProblem() if not missing else None
        needsTorch = "torch" in missing
        first = self.installFirst(engine)
        if setupProblem:
            # The model's own command pins what it needs, so installing fixes it.
            status = tr("Installed, but not usable yet. {problem}").format(problem=setupProblem)
        elif not missing and modelCache.isDownloaded(info):
            status = tr("Installed and downloaded.")
        elif not missing:
            status = tr("Installed. {note}").format(note=tr(info.downloadNote))
        elif missing == ["torch"]:
            status = tr("Installed, but PyTorch is missing: press Install PyTorch.")
        elif needsTorch:
            # Installing the model first would pull in a PyTorch that cannot use the GPU.
            status = tr(
                "Not installed. PyTorch comes first: press Install PyTorch, then Install "
                "Model once the app has started again."
            )
        elif first:
            status = tr(
                "Not installed yet. Install {model} first: the models install one after the "
                "other, in the order listed, which is the order they were tested in together."
            ).format(model=first.info.displayName)
        else:
            status = tr("Not installed yet.")
        self.statusLabel.setText(status)
        offerInstall = bool(setupProblem) or (bool(missing) and missing != ["torch"])
        # Once detection has said which PyTorch this computer should have.
        offerTorch = needsTorch and self.torchCommand is not None
        self.installPanel.setVisible(offerInstall or offerTorch)
        self.installTorchFirstButton.setVisible(offerTorch)
        self.installButton.setVisible(offerInstall)
        self.installButton.setEnabled(offerInstall and not needsTorch and not first)
        self.installExplanationLabel.setVisible(offerInstall)
        self.installExplanationLabel.setText(
            self.installExplanation(info.displayName, info.installCommand)
        )

    @staticmethod
    def installExplanation(model: str, command: str) -> str:
        before = tr(
            "Install Model closes the app and opens a terminal window that runs this "
            "command, to install {model} into the app's own Python environment:"
        ).format(model=model)
        after = tr(
            "The download can take several minutes. When it is over, the window says "
            "whether the install worked, and the app starts again by itself."
        )
        return (
            f"<p>{escape(before)}</p>"
            f"<p><code>{escape(command, quote=False)}</code></p>"
            f"<p>{escape(after)}</p>"
        )

    def onInstallClicked(self) -> None:
        info = self.selectedEngine().info
        if self.confirmInstall(info.displayName):
            self.installRequested.emit(info.displayName, info.installCommand)

    def onInstallTorchClicked(self) -> None:
        if self.torchCommand and self.confirmInstall("PyTorch", tr("Install PyTorch")):
            self.installRequested.emit("PyTorch", self.torchCommand)

    def confirmInstall(self, model: str, title: str | None = None) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(title or tr("Install Model"))
        box.setText(
            tr(
                "Install {model}? The app closes, a terminal window runs the install, and "
                "the app starts again when it has finished."
            ).format(model=model)
        )
        installButton = box.addButton(tr("Install"), QMessageBox.ButtonRole.AcceptRole)
        cancelButton = box.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(installButton)
        box.setEscapeButton(cancelButton)
        box.exec()
        return box.clickedButton() is installButton

    def onLicenseToggled(self, accepted: bool) -> None:
        workbenchSettings.setLicenseAccepted(self.selectedEngine().info.engineId, accepted)
        self.selectionChanged.emit()

    # Hardware ------------------------------------------------------------

    def startDetection(self) -> None:
        if self.hardwareWorker is not None:
            return
        self.detectButton.setEnabled(False)
        worker = HardwareWorker(self.detector, parent=self)
        worker.detected.connect(self.onHardwareDetected)
        worker.finished.connect(self.onDetectionFinished)
        self.hardwareWorker = worker
        worker.start()

    def onDetectionFinished(self) -> None:
        if self.hardwareWorker is not None:
            self.hardwareWorker.deleteLater()
            self.hardwareWorker = None
        self.detectButton.setEnabled(True)

    def waitForDetection(self, timeoutMs: int = detectionWaitMs) -> None:
        if self.hardwareWorker is not None:
            self.hardwareWorker.wait(timeoutMs)

    def onHardwareDetected(self, info: HardwareInfo) -> None:
        self.hardware = info
        self.cpuLabel.setText(
            tr("{name} ({count} threads)").format(name=info.cpuName, count=info.cpuCores)
        )
        if not info.torchVersion:
            self.torchLabel.setText(tr("Not installed"))
        elif info.cudaVersion:
            self.torchLabel.setText(f"{info.torchVersion}, CUDA {info.cudaVersion}")
        else:
            self.torchLabel.setText(
                tr("{version}, CPU only").format(version=info.torchVersion)
            )
        self.hardwareNotesLabel.setText("\n\n".join(info.notes))
        self.hardwareNotesLabel.setVisible(bool(info.notes))
        self.torchCommand = torchInstallCommand(info)
        torchMissing = info.torchVersion is None
        self.torchBanner.setVisible(torchMissing and self.torchCommand is not None)
        self.installTorchButton.setVisible(self.torchCommand is not None and not torchMissing)
        if self.engines:
            self.showInstallState(self.selectedEngine())
        self.fillDevices(info)
        device = info.device(self.selectedDeviceId())
        label = describeDevice(device) if device else tr("CPU")
        self.reportStatus(tr("Models will run on the {device}.").format(device=label))
        self.selectionChanged.emit()

    def fillDevices(self, info: HardwareInfo) -> None:
        for button in self.deviceButtons.values():
            self.deviceGroup.removeButton(button)
            button.deleteLater()
        self.deviceButtons.clear()
        saved = workbenchSettings.loadDeviceId()
        usableIds = [device.deviceId for device in info.usableDevices]
        chosen = saved if saved in usableIds else info.bestDeviceId
        self.deviceGroup.blockSignals(True)
        for device in info.devices:
            button = QRadioButton(self.deviceLabel(device))
            button.setEnabled(device.usable)
            button.setChecked(device.deviceId == chosen)
            self.deviceGroup.addButton(button)
            self.deviceLayout.addWidget(button)
            self.deviceButtons[device.deviceId] = button
        self.deviceGroup.blockSignals(False)

    @staticmethod
    def deviceLabel(device: ComputeDevice) -> str:
        if not device.usable:
            return tr("{device} (needs PyTorch with CUDA)").format(device=describeDevice(device))
        return describeDevice(device)

    def onDeviceToggled(self, button: QRadioButton, checked: bool) -> None:
        if not checked:
            return
        deviceId = self.selectedDeviceId()
        workbenchSettings.saveDeviceId(deviceId)
        self.reportStatus(
            tr("Models will run on the {device}.").format(device=self.selectedDeviceLabel())
        )
        self.selectionChanged.emit()

    def selectedDeviceId(self) -> str:
        for deviceId, button in self.deviceButtons.items():
            if button.isChecked():
                return deviceId
        # Before detection finishes: what was chosen last time, else the CPU.
        return workbenchSettings.loadDeviceId() or cpuDeviceId

    def selectedDeviceLabel(self) -> str:
        device = self.hardware.device(self.selectedDeviceId()) if self.hardware else None
        return describeDevice(device) if device else self.selectedDeviceId().upper()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Only reached when shown on its own, as in tests; the main window
        # waits for detection itself.
        self.waitForDetection()
        super().closeEvent(event)
