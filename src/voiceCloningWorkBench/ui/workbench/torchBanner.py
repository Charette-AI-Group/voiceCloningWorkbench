"""The banner across the top of Choose Model while PyTorch is not installed.

Every voice model runs on PyTorch, so until it is installed no model can be
installed or used. A greyed Install Model button says something is in the way
but not what, and it says it once per model. The banner says it once for all
of them, above them, and holds the button that clears the way.

It stands out in the theme's own accent, as the open tab does (see
tabStyling), so it suits light and dark alike and follows a change of theme.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench.services.translationService import tr
from voiceCloningWorkBench.ui.widgets.tabStyling import blend, pageInkAccent, styleKey

groundTint = 0.14  # how far the banner's ground moves from the page towards the accent
accentEdge = 6  # px of accent down its left side
iconSize = 32
titleScale = 1.15


class TorchBanner(QFrame):
    installClicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("torchBanner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        icon = QLabel()
        icon.setPixmap(
            self.style()
            .standardIcon(QStyle.StandardPixmap.SP_MessageBoxInformation)
            .pixmap(iconSize, iconSize)
        )
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        text = QVBoxLayout()
        self.titleLabel = QLabel(tr("Install PyTorch First - Every Model Needs It"))
        self.titleLabel.setObjectName("torchBannerTitle")
        font = self.titleLabel.font()
        font.setPointSizeF(font.pointSizeF() * titleScale)
        font.setBold(True)
        self.titleLabel.setFont(font)
        text.addWidget(self.titleLabel)
        self.messageLabel = QLabel(
            tr(
                "All the voice models run on PyTorch, which is not installed yet, so none of "
                "them can be installed or used until it is. Install it once, for all of them: "
                "Install PyTorch closes the app, installs it in a terminal window, and starts "
                "the app again. Then install the models, in the order listed."
            )
        )
        self.messageLabel.setObjectName("torchBannerMessage")
        self.messageLabel.setWordWrap(True)
        text.addWidget(self.messageLabel)
        buttonRow = QHBoxLayout()
        self.installButton = QPushButton(tr("Install PyTorch"))
        self.installButton.setObjectName("bannerInstallTorchButton")
        self.installButton.clicked.connect(self.installClicked)
        buttonRow.addWidget(self.installButton)
        buttonRow.addStretch()
        text.addLayout(buttonRow)
        layout.addLayout(text, 1)

        self.styledFor: tuple[str, str, str] | None = None
        self.applyTheme()
        application = QApplication.instance()
        if application is not None:
            # The signal the tabs rebuild on too; see FullWidthTabWidget.
            application.paletteChanged.connect(self.applyTheme)

    def applyTheme(self, *_args: object) -> None:
        built = styleKey(self)
        if built == self.styledFor:
            return
        self.styledFor = built
        page, _ink, accentColour = pageInkAccent(self)
        ground = blend(page, accentColour, groundTint).name()
        accent = accentColour.name()
        # Scoped to the frame by name, so its labels and button keep their own look.
        self.setStyleSheet(
            f"QFrame#torchBanner {{"
            f"background: {ground};"
            f"border: 1px solid {accent};"
            f"border-left: {accentEdge}px solid {accent};"
            "border-radius: 4px;"
            "}"
        )
