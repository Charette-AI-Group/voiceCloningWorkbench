"""The user manual, shown by the app in a window of its own.

The manual is Markdown. The program Windows opens .md files with may show it
as raw markup, and would not follow a link to a heading, so the app shows it
itself, as Image Search Workbench does. This manual is several pages, so links
between them open here, and Back and Contents find the way back; a link to
anywhere else opens in the browser.

Pages are read here, not glanced at, so the text is larger than the app's
labels and the lines a little apart. Smaller Text and Larger Text (or Ctrl
with + and -, or with the mouse wheel) change its size, keeping the reader's
place, and the size chosen is remembered.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QUrl
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QKeySequence,
    QTextBlock,
    QTextBlockFormat,
    QTextCursor,
    QTextDocument,
    QTextTable,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import manualService, manualTextSize
from voiceCloningWorkBench.services.translationService import tr
from voiceCloningWorkBench.ui.dialogs.errorDialog import showError

viewerSize = (900, 780)  # at most; less on a smaller screen
screenShare = 0.9  # of the screen's free room, at most
pageMargin = 16  # px around the text
cellPadding = 7  # px around the text in a table
lineSpacingPercent = 125  # of the font's height, from one line to the next
barTextSize = 11  # points, for the buttons: a reader who needs them must read them


@dataclass(frozen=True)
class Place:
    """Where the reader was: a page, and the number of the block at the top of the view."""

    page: Path
    block: int


class ManualViewer(QDialog):
    # On the class: Qt can send changeEvent before __init__ has set anything.
    page: Path | None = None

    def __init__(self, homePage: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{tr('User Manual')} - {appConfig.appName}")
        self.resize(*fittedSize())
        self.homePage = homePage
        self.history: list[Place] = []
        self.textSize = 0  # points; set below
        self.browser = QTextBrowser()
        self.browser.setObjectName("manualBrowser")
        self.browser.setOpenLinks(False)
        self.browser.anchorClicked.connect(self.onLinkClicked)
        # Ctrl and the wheel: QTextBrowser would zoom by itself, without remembering.
        self.browser.viewport().installEventFilter(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.buildBar())
        layout.addWidget(self.browser, 1)
        self.setTextSize(manualTextSize.loadTextSize(), remember=False)

    def buildBar(self) -> QWidget:
        """Back and Contents at the left; the text size at the right."""
        bar = QWidget()
        bar.setObjectName("manualBar")
        barFont = QFont(bar.font())
        barFont.setPointSize(barTextSize)
        bar.setFont(barFont)
        row = QHBoxLayout(bar)
        row.setContentsMargins(pageMargin, 8, pageMargin, 8)

        zoomIn = QKeySequence.keyBindings(QKeySequence.StandardKey.ZoomIn)
        zoomOut = QKeySequence.keyBindings(QKeySequence.StandardKey.ZoomOut)
        back = QKeySequence.keyBindings(QKeySequence.StandardKey.Back)
        self.backButton = self.barButton(
            tr("Back"), tr("Go back to where you were (Alt+Left)"), back, self.goBack
        )
        self.contentsButton = self.barButton(
            tr("Contents"),
            tr("The manual's first page, which lists the others"),
            [],
            self.showContents,
        )
        self.smallerButton = self.barButton(
            tr("Smaller Text"),
            tr("Smaller text (Ctrl+Minus, or Ctrl and the mouse wheel)"),
            zoomOut,
            lambda: self.setTextSize(self.textSize - 1),
        )
        self.largerButton = self.barButton(
            tr("Larger Text"),
            tr("Larger text (Ctrl+Plus, or Ctrl and the mouse wheel)"),
            # The plus key without Shift too, as browsers take it.
            [*zoomIn, QKeySequence("Ctrl+=")],
            lambda: self.setTextSize(self.textSize + 1),
        )
        self.normalButton = self.barButton(
            tr("Normal Size"),
            tr("Text at its usual size, {size} points (Ctrl+0)").format(
                size=appConfig.manualTextSize
            ),
            [QKeySequence("Ctrl+0")],
            lambda: self.setTextSize(appConfig.manualTextSize),
        )
        self.backButton.setEnabled(False)
        row.addWidget(self.backButton)
        row.addWidget(self.contentsButton)
        row.addStretch()
        row.addWidget(QLabel(tr("Text Size:")))
        for button in (self.smallerButton, self.largerButton, self.normalButton):
            row.addWidget(button)
        return bar

    def barButton(
        self, text: str, toolTip: str, keys: list[QKeySequence], act: Callable[[], None]
    ) -> QPushButton:
        """A button, and an action of the window's for its keys."""
        button = QPushButton(text)
        button.setToolTip(toolTip)
        # The page keeps the keys: in a dialog Enter presses the focused
        # button, and the arrows and Page Down should scroll the text.
        button.setAutoDefault(False)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.clicked.connect(lambda: act())
        action = QAction(text, self)
        action.setShortcuts(keys)
        action.triggered.connect(lambda: act())
        self.addAction(action)
        return button

    # Opening pages

    def showManual(self) -> None:
        """Bring the manual forward: at its first page, or where it is being read.

        Raises OSError if the first page cannot be read.
        """
        if not self.isVisible():
            self.history.clear()
            self.openPage(self.homePage)
        self.show()
        self.raise_()
        self.activateWindow()
        self.browser.setFocus()

    def openPage(self, page: Path, section: str = "") -> None:
        """Show a page at a section's heading, or at the top; OSError if it cannot be read."""
        self.loadPage(page)
        block = self.headingBlock(section) if section else None
        if block is None:
            self.browser.verticalScrollBar().setValue(0)
        else:
            self.scrollToBlock(block)
        self.backButton.setEnabled(bool(self.history))

    def loadPage(self, page: Path) -> None:
        text = manualService.readPage(page)
        self.page = page
        document = self.browser.document()
        document.setMarkdown(text, QTextDocument.MarkdownFeature.MarkdownDialectGitHub)
        document.setDocumentMargin(pageMargin)
        self.spaceOut(document)
        # Loaded into the document, the cursor is left at the end, where showing scrolls to.
        self.browser.moveCursor(QTextCursor.MoveOperation.Start)

    def spaceOut(self, document: QTextDocument) -> None:
        """Lines and table cells a little apart, which long reading needs, and nothing cut off."""
        spacing = QTextBlockFormat()
        spacing.setLineHeight(
            lineSpacingPercent, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
        )
        spacing.setNonBreakableLines(False)  # a long command wraps rather than runs off the edge
        cursor = QTextCursor(document)
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.mergeBlockFormat(spacing)
        for frame in document.rootFrame().childFrames():
            if isinstance(frame, QTextTable):
                tableFormat = frame.format()
                tableFormat.setCellPadding(cellPadding)
                frame.setFormat(tableFormat)

    def onLinkClicked(self, url: QUrl) -> None:
        target = QUrl.fromLocalFile(str(self.page)).resolved(url)
        if target.isLocalFile():
            self.follow(Path(target.toLocalFile()), target.fragment())
        elif not QDesktopServices.openUrl(target):
            showError(
                self,
                tr("User Manual"),
                tr("Could not open your browser. The page is at:\n\n{url}").format(
                    url=target.toString()
                ),
            )

    def showContents(self) -> None:
        """The first page of the manual being read, which may be the other language's."""
        self.follow(self.page.with_name(self.homePage.name))

    def follow(self, page: Path, section: str = "") -> None:
        """Open a page, remembering this place for Back."""
        here = self.place()
        try:
            self.history.append(here)
            self.openPage(page, section)
        except OSError as exc:
            self.history.pop()
            self.reportUnreadable(exc)

    def goBack(self) -> None:
        if not self.history:
            return
        place = self.history.pop()
        self.backButton.setEnabled(bool(self.history))
        self.returnTo(place)

    def reportUnreadable(self, error: OSError) -> None:
        showError(
            self,
            tr("User Manual"),
            tr("Could not open this page of the manual: {error}").format(error=error),
        )

    # The reader's place

    def place(self) -> Place:
        atTop = self.browser.verticalScrollBar().value() == 0
        top = 0 if atTop else self.browser.cursorForPosition(QPoint(pageMargin, 0)).blockNumber()
        return Place(self.page, top)

    def returnTo(self, place: Place) -> None:
        try:
            self.loadPage(place.page)
        except OSError as exc:
            self.reportUnreadable(exc)
            return
        self.scrollToBlock(self.browser.document().findBlockByNumber(place.block))

    def headingBlock(self, section: str) -> QTextBlock | None:
        """The page's heading named `section`, or None."""
        block = self.browser.document().begin()
        while block.isValid():
            if (
                block.blockFormat().headingLevel()
                and manualService.sectionOf(block.text()) == section
            ):
                return block
            block = block.next()
        return None

    def scrollToBlock(self, block: QTextBlock) -> None:
        document = self.browser.document()
        top = document.documentLayout().blockBoundingRect(block).top()
        # A heading at the very top keeps the page's margin, as when the page opens.
        self.browser.verticalScrollBar().setValue(
            int(top) if top > document.documentMargin() else 0
        )

    # The text size

    def setTextSize(self, size: int, remember: bool = True) -> None:
        """Text at `size` points, kept in range; the reader stays where they were."""
        size = manualTextSize.clamped(size)
        if size == self.textSize:
            return
        place = self.place() if self.page is not None else None
        self.textSize = size
        font = QFont(self.browser.font())
        font.setPointSize(size)
        self.browser.setFont(font)  # headings and code keep their proportion to it
        if place is not None:
            self.scrollToBlock(self.browser.document().findBlockByNumber(place.block))
        smallest, largest = appConfig.manualTextSizeRange
        self.smallerButton.setEnabled(size > smallest)
        self.largerButton.setEnabled(size < largest)
        self.normalButton.setEnabled(size != appConfig.manualTextSize)
        if remember:
            manualTextSize.saveTextSize(size)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            isinstance(event, QWheelEvent)
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            turned = event.angleDelta().y()
            if turned:
                self.setTextSize(self.textSize + (1 if turned > 0 else -1))
            return True
        return super().eventFilter(watched, event)

    def changeEvent(self, event: QEvent) -> None:
        """Links take the theme's colour when a page is loaded, so a new theme loads it again.

        Kept, they would be dark blue on dark grey after switching to Dark.
        """
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and self.page is not None:
            self.returnTo(self.place())


def fittedSize() -> tuple[int, int]:
    """`viewerSize`, or less where the screen has less room."""
    width, height = viewerSize
    screen = QGuiApplication.primaryScreen()
    if screen is not None:
        room = screen.availableGeometry()
        width = min(width, int(room.width() * screenShare))
        height = min(height, int(room.height() * screenShare))
    return width, height
