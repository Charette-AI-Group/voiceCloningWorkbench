"""Step 2: choose the AI model, and the CPU or GPU it runs on."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench.models.hardware import ComputeDevice, HardwareInfo, cpuDeviceId
from voiceCloningWorkBench.services.cloning import workbenchSettings
from voiceCloningWorkBench.services.engines.voiceEngine import VoiceEngine
from voiceCloningWorkBench.services.hardware.hardwareWorker import HardwareWorker
from voiceCloningWorkBench.services.recording.recordingService import formatDuration
from voiceCloningWorkBench.ui.widgets.reportingView import ReportingView

detectionWaitMs = 10000


class ModelView(ReportingView):
    # Model, device or licence agreement changed.
    selectionChanged = Signal()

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

        layout = QVBoxLayout(self)
        layout.addWidget(self.buildModelGroup(), 3)
        layout.addWidget(self.buildHardwareGroup(), 2)
        self.connectSignals()
        self.fillEngines()

    # Building ------------------------------------------------------------

    def buildModelGroup(self) -> QGroupBox:
        group = QGroupBox("Voice Model")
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
        form.addRow("Languages", self.languagesLabel)
        form.addRow("Recording", self.recordingNeedsLabel)
        form.addRow("License", self.licenseLabel)
        form.addRow("Status", self.statusLabel)
        details.addLayout(form)

        installRow = QHBoxLayout()
        self.installCommandEdit = QLineEdit()
        self.installCommandEdit.setObjectName("installCommandEdit")
        self.installCommandEdit.setReadOnly(True)
        self.copyInstallButton = QPushButton("Copy Command")
        installRow.addWidget(QLabel("Install With"))
        installRow.addWidget(self.installCommandEdit, 1)
        installRow.addWidget(self.copyInstallButton)
        details.addLayout(installRow)
        self.installNoteLabel = self.wrappingLabel()
        details.addWidget(self.installNoteLabel)

        self.licenseCheck = QCheckBox("I Agree To This Model's License")
        self.licenseCheck.setObjectName("licenseCheck")
        details.addWidget(self.licenseCheck)
        details.addStretch()
        layout.addLayout(details, 1)
        return group

    def buildHardwareGroup(self) -> QGroupBox:
        group = QGroupBox("Hardware For Training And Speaking")
        layout = QVBoxLayout(group)
        form = QFormLayout()
        self.cpuLabel = self.wrappingLabel("Detecting...")
        self.torchLabel = self.wrappingLabel("Detecting...")
        form.addRow("Processor", self.cpuLabel)
        form.addRow("PyTorch", self.torchLabel)
        layout.addLayout(form)

        layout.addWidget(QLabel("Run The Model On"))
        self.deviceGroup = QButtonGroup(self)
        self.deviceLayout = QVBoxLayout()
        layout.addLayout(self.deviceLayout)
        self.hardwareNotesLabel = self.wrappingLabel()
        self.hardwareNotesLabel.setObjectName("hardwareNotesLabel")
        layout.addWidget(self.hardwareNotesLabel)

        buttonRow = QHBoxLayout()
        self.detectButton = QPushButton("Detect Again")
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
        self.copyInstallButton.clicked.connect(self.onCopyInstallClicked)
        self.detectButton.clicked.connect(self.startDetection)
        self.deviceGroup.buttonToggled.connect(self.onDeviceToggled)

    # Models --------------------------------------------------------------

    def fillEngines(self) -> None:
        savedId = workbenchSettings.loadEngineId()
        self.engineList.blockSignals(True)
        for engine in self.engines:
            installed = "Installed" if engine.isInstalled() else "Not Installed"
            item = QListWidgetItem(f"{engine.info.displayName}\n{installed}")
            item.setData(Qt.ItemDataRole.UserRole, engine.info.engineId)
            self.engineList.addItem(item)
        ids = [engine.info.engineId for engine in self.engines]
        self.engineList.setCurrentRow(ids.index(savedId) if savedId in ids else 0)
        self.engineList.blockSignals(False)
        self.showEngine(self.selectedEngine())

    def selectedEngine(self) -> VoiceEngine:
        return self.engines[max(0, self.engineList.currentRow())]

    def onEngineChanged(self) -> None:
        engine = self.selectedEngine()
        workbenchSettings.saveEngineId(engine.info.engineId)
        self.showEngine(engine)
        self.reportStatus(f"{engine.info.displayName} selected.")
        self.selectionChanged.emit()

    def showEngine(self, engine: VoiceEngine) -> None:
        info = engine.info
        self.engineTitle.setText(info.displayName)
        self.engineSummary.setText(info.summary)
        self.languagesLabel.setText(", ".join(name for _code, name in info.languages))
        self.recordingNeedsLabel.setText(
            f"At least {formatDuration(info.minSeconds)}, best with "
            f"{formatDuration(info.recommendedSeconds)} or more. {info.referenceNote}"
        )
        self.licenseLabel.setText(
            f'<a href="{escape(info.licenseUrl)}">{escape(info.licenseName)}</a>'
        )
        missing = engine.missingModules()
        setupProblem = engine.setupProblem() if not missing else None
        if setupProblem:
            self.statusLabel.setText(f"Installed, but not usable yet. {setupProblem}")
        elif not missing:
            self.statusLabel.setText(f"Installed. {info.downloadNote}")
        elif missing == ["torch"]:
            self.statusLabel.setText(
                "Installed, but PyTorch is missing. Install it as shown under Hardware "
                "below, then restart the app."
            )
        else:
            self.statusLabel.setText(
                "Not installed. Run the command below in a terminal, in the project "
                "folder with its environment activated, then restart the app."
            )
        self.installCommandEdit.setText(info.installCommand)
        self.installNoteLabel.setText(info.installNote)
        self.installNoteLabel.setVisible(bool(info.installNote))
        self.licenseCheck.blockSignals(True)
        self.licenseCheck.setVisible(info.requiresLicenseAgreement)
        self.licenseCheck.setChecked(workbenchSettings.isLicenseAccepted(info.engineId))
        self.licenseCheck.blockSignals(False)

    def onLicenseToggled(self, accepted: bool) -> None:
        workbenchSettings.setLicenseAccepted(self.selectedEngine().info.engineId, accepted)
        self.selectionChanged.emit()

    def onCopyInstallClicked(self) -> None:
        QGuiApplication.clipboard().setText(self.installCommandEdit.text())
        self.reportStatus("Install command copied.")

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
        self.cpuLabel.setText(f"{info.cpuName} ({info.cpuCores} threads)")
        if info.torchVersion:
            cuda = f", CUDA {info.cudaVersion}" if info.cudaVersion else ", CPU only"
            self.torchLabel.setText(f"{info.torchVersion}{cuda}")
        else:
            self.torchLabel.setText("Not installed")
        self.hardwareNotesLabel.setText("\n\n".join(info.notes))
        self.hardwareNotesLabel.setVisible(bool(info.notes))
        self.fillDevices(info)
        device = info.device(self.selectedDeviceId())
        self.reportStatus(f"Models will run on the {device.label if device else 'CPU'}.")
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
            return f"{device.label} (needs PyTorch with CUDA)"
        return device.label

    def onDeviceToggled(self, button: QRadioButton, checked: bool) -> None:
        if not checked:
            return
        deviceId = self.selectedDeviceId()
        workbenchSettings.saveDeviceId(deviceId)
        self.reportStatus(f"Models will run on the {self.selectedDeviceLabel()}.")
        self.selectionChanged.emit()

    def selectedDeviceId(self) -> str:
        for deviceId, button in self.deviceButtons.items():
            if button.isChecked():
                return deviceId
        # Before detection finishes: what was chosen last time, else the CPU.
        return workbenchSettings.loadDeviceId() or cpuDeviceId

    def selectedDeviceLabel(self) -> str:
        device = self.hardware.device(self.selectedDeviceId()) if self.hardware else None
        return device.label if device else self.selectedDeviceId().upper()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Only reached when shown on its own, as in tests; the main window
        # waits for detection itself.
        self.waitForDetection()
        super().closeEvent(event)
