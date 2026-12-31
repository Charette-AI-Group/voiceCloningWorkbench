"""Tests for the manual shown by the app: its pages, its links and its text size."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QKeySequence, QTextTable, QWheelEvent
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.ui.dialogs import manualViewer as viewerModule
from voiceCloningWorkBench.ui.dialogs.manualViewer import ManualViewer, cellPadding, pageMargin

filler = "\n\n".join(f"Paragraph {number} of filler text." for number in range(80))


@pytest.fixture
def viewer(qtbot, tmp_path) -> ManualViewer:
    """A manual of two pages, on screen at its first."""
    (tmp_path / "README.md").write_text(
        f"# First Page\n\n{filler}\n\n## Far Down\n\n{filler}\n", encoding="utf-8"
    )
    (tmp_path / "other.md").write_text(
        f"# Other Page\n\n{filler}\n\n## Régler\n\n[Site](https://example.invalid/)\n\n{filler}\n",
        encoding="utf-8",
    )
    made = ManualViewer(tmp_path / "README.md")
    qtbot.addWidget(made)
    made.showManual()
    qtbot.waitExposed(made)
    return made


def click(viewer: ManualViewer, link: str) -> None:
    viewer.browser.anchorClicked.emit(QUrl(link))


def topText(viewer: ManualViewer) -> str:
    """The text at the top of what the reader sees."""
    return viewer.browser.cursorForPosition(QPoint(pageMargin + 4, 4)).block().text()


def textPointSize(viewer: ManualViewer) -> float:
    """The size the manual's ordinary text is drawn at."""
    block = viewer.browser.document().findBlockByNumber(1)
    return block.begin().fragment().charFormat().font().pointSizeF()


def testItOpensAtTheTopOfTheFirstPage(viewer) -> None:
    assert viewer.browser.toPlainText().startswith("First Page")
    assert viewer.browser.verticalScrollBar().value() == 0
    assert not viewer.backButton.isEnabled()


def testALinkToAnotherPageOpensItHereAndBackReturns(viewer) -> None:
    click(viewer, "#far-down")
    assert topText(viewer) == "Far Down"

    click(viewer, "other.md#régler")
    assert viewer.page.name == "other.md"
    assert topText(viewer) == "Régler"

    viewer.backButton.click()
    assert viewer.page.name == "README.md"
    assert topText(viewer) == "Far Down"  # where the reader was, not the top

    viewer.backButton.click()
    assert topText(viewer) == "First Page"
    assert not viewer.backButton.isEnabled()


def testContentsGoesToTheFirstPage(viewer) -> None:
    click(viewer, "other.md")

    viewer.contentsButton.click()

    assert topText(viewer) == "First Page"
    viewer.backButton.click()
    assert topText(viewer) == "Other Page"


def testContentsStaysInTheLanguageBeingRead(qtbot) -> None:
    viewer = ManualViewer(appConfig.manualPath)
    qtbot.addWidget(viewer)
    viewer.showManual()
    click(viewer, "fr/README.md")
    click(viewer, "choose-a-model.md")

    viewer.contentsButton.click()

    assert viewer.page == appConfig.frenchManualPath


def testALinkOutOfTheManualOpensInTheBrowser(viewer, monkeypatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(
        viewerModule.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()) or True
    )

    click(viewer, "https://example.invalid/page")

    assert opened == ["https://example.invalid/page"]
    assert viewer.page.name == "README.md"


def testABrowserThatWillNotOpenIsReportedWithTheAddress(viewer, monkeypatch) -> None:
    shown: list[str] = []
    monkeypatch.setattr(viewerModule.QDesktopServices, "openUrl", lambda url: False)
    monkeypatch.setattr(viewerModule, "showError", lambda parent, title, text: shown.append(text))

    click(viewer, "https://example.invalid/page")

    assert "https://example.invalid/page" in shown[0]


def testAPageThatCannotBeReadIsReportedAndTheReaderStays(viewer, monkeypatch) -> None:
    shown: list[str] = []
    monkeypatch.setattr(viewerModule, "showError", lambda parent, title, text: shown.append(text))
    click(viewer, "#far-down")

    click(viewer, "gone.md")

    assert "gone.md" in shown[0]
    assert topText(viewer) == "Far Down"
    assert len(viewer.history) == 1  # the failed page is no place to go back from


def testAskingAgainKeepsTheReadersPlaceButReopeningStartsOver(viewer) -> None:
    click(viewer, "other.md")
    viewer.showManual()
    assert viewer.page.name == "other.md"

    viewer.close()
    viewer.showManual()
    assert topText(viewer) == "First Page"
    assert not viewer.backButton.isEnabled()


@pytest.mark.parametrize("home", [appConfig.manualPath, appConfig.frenchManualPath])
def testEveryLinkInTheRealManualOpensAtItsSection(qtbot, monkeypatch, home: Path) -> None:
    """As clicked: the address as Qt reads it from the page, accents and all."""
    monkeypatch.setattr(viewerModule, "showError", lambda parent, title, text: pytest.fail(text))
    viewer = ManualViewer(home)
    qtbot.addWidget(viewer)
    viewer.showManual()
    sections = 0
    for page in sorted(home.parent.glob("*.md")):
        viewer.openPage(page)
        for link in linksOf(viewer):
            url = QUrl(link)
            if url.scheme():
                continue
            viewer.openPage(page)
            click(viewer, link)
            assert viewer.page.resolve() == (page.parent / (url.path() or page.name)).resolve()
            if url.hasFragment():
                sections += 1
                assert viewer.headingBlock(url.fragment()) is not None, link
    assert sections >= 4


def linksOf(viewer: ManualViewer) -> list[str]:
    links = []
    block = viewer.browser.document().begin()
    while block.isValid():
        iterator = block.begin()
        while not iterator.atEnd():
            link = iterator.fragment().charFormat().anchorHref()
            if link:
                links.append(link)
            iterator += 1
        block = block.next()
    return links


def testTheTextIsLargerThanTheAppsLabels(viewer) -> None:
    assert viewer.textSize == appConfig.manualTextSize
    assert textPointSize(viewer) >= viewer.font().pointSizeF() + 3
    assert viewer.largerButton.font().pointSizeF() > viewer.font().pointSizeF()


def testLargerAndSmallerTextChangeTheSizeAndItIsRemembered(qtbot, viewer) -> None:
    start = viewer.textSize
    viewer.largerButton.click()
    viewer.largerButton.click()
    assert viewer.textSize == start + 2
    assert textPointSize(viewer) > start + 1
    viewer.smallerButton.click()

    again = ManualViewer(viewer.homePage)  # the next time the app runs
    qtbot.addWidget(again)
    assert again.textSize == start + 1
    again.normalButton.click()
    assert again.textSize == appConfig.manualTextSize
    assert not again.normalButton.isEnabled()


def testTheSizeCarriesOverToTheNextPage(viewer) -> None:
    viewer.setTextSize(20)

    click(viewer, "other.md")

    assert textPointSize(viewer) > 19


def testTheButtonsStopAtTheEndsOfTheRange(viewer) -> None:
    smallest, largest = appConfig.manualTextSizeRange
    viewer.setTextSize(largest)
    assert not viewer.largerButton.isEnabled() and viewer.smallerButton.isEnabled()
    viewer.setTextSize(smallest)
    assert not viewer.smallerButton.isEnabled() and viewer.largerButton.isEnabled()


def testTheWheelWithCtrlChangesTheSize(viewer) -> None:
    start = viewer.textSize
    centre = QPointF(viewer.browser.viewport().rect().center())
    for turn in (120, 120, -120):
        wheel = QWheelEvent(
            centre,
            viewer.browser.viewport().mapToGlobal(centre),
            QPoint(),
            QPoint(0, turn),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.ControlModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(viewer.browser.viewport(), wheel)

    assert viewer.textSize == start + 1


def testTheButtonsHaveKeys(viewer) -> None:
    keys = {
        action.text(): [key.toString() for key in action.shortcuts()] for action in viewer.actions()
    }
    assert {"Ctrl++", "Ctrl+="} <= set(keys["Larger Text"])
    assert "Ctrl+-" in keys["Smaller Text"]
    assert keys["Normal Size"] == [QKeySequence("Ctrl+0").toString()]
    assert "Alt+Left" in keys["Back"]


def testChangingTheSizeKeepsTheReadersPlace(viewer) -> None:
    click(viewer, "#far-down")
    for _ in range(6):
        viewer.largerButton.click()
        assert topText(viewer) == "Far Down"


def testThePageKeepsTheKeysSoEnterPressesNoButton(qtbot, viewer) -> None:
    start = viewer.textSize
    click(viewer, "other.md")

    assert viewer.focusWidget() is viewer.browser
    qtbot.keyClick(viewer.browser, Qt.Key.Key_Return)
    qtbot.keyClick(viewer, Qt.Key.Key_Return)

    assert viewer.textSize == start
    assert viewer.page.name == "other.md"


def testLinksFollowAChangeOfTheme(qapp, viewer, observableColorScheme) -> None:
    """Drawn in the old theme's colour they are dark blue on dark grey."""
    if not observableColorScheme:
        pytest.skip("this platform plugin does not change theme")
    qapp.styleHints().setColorScheme(Qt.ColorScheme.Light)
    qapp.processEvents()
    click(viewer, "other.md#régler")

    def linkColour() -> str:
        block = viewer.headingBlock("régler").next()
        return block.begin().fragment().charFormat().foreground().color().name()

    light = linkColour()
    qapp.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    qapp.processEvents()

    assert linkColour() != light
    assert topText(viewer) == "Régler"


def testTablesHaveRoomAndLongCommandsWrap(qtbot, tmp_path) -> None:
    page = tmp_path / "README.md"
    page.write_text(
        "| A | B |\n|---|---|\n| 1 | 2 |\n\n```powershell\npip install "
        + "package " * 60
        + "\n```\n",
        encoding="utf-8",
    )
    viewer = ManualViewer(page)
    qtbot.addWidget(viewer)
    viewer.showManual()

    tables = [
        frame
        for frame in viewer.browser.document().rootFrame().childFrames()
        if isinstance(frame, QTextTable)
    ]
    assert [table.format().cellPadding() for table in tables] == [cellPadding]
    assert viewer.browser.horizontalScrollBar().maximum() == 0
