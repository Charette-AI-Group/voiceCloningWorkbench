"""Tests for Options > File Locations, and moving folders at startup."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.services import folderService
from voiceCloningWorkBench.ui import foldersMenu
from voiceCloningWorkBench.ui import mainWindow as mainWindowModule
from voiceCloningWorkBench.ui.dialogs import folderMoveDialog
from voiceCloningWorkBench.ui.foldersMenu import later, restartNow
from voiceCloningWorkBench.ui.mainWindow import MainWindow


def openWindow(qtbot) -> MainWindow:
    folderService.applyFolders({})
    mainWindow = MainWindow()
    qtbot.addWidget(mainWindow)
    mainWindow.show()
    return mainWindow


def chooseFolder(monkeypatch, mainWindow: MainWindow, chosen: Path, answer, move=True) -> None:
    menu = mainWindow.foldersMenu
    monkeypatch.setattr(menu, "askForFolder", lambda kind: chosen)
    monkeypatch.setattr(menu, "confirmChange", lambda change: (answer, move))


def testTheFoldersMenuSitsAboveLanguageAndOffersEachFolder(qtbot) -> None:
    mainWindow = openWindow(qtbot)

    options = [a.text() for a in mainWindow.optionsMenu.actions() if not a.isSeparator()]
    folders = [a.text() or "---" for a in mainWindow.foldersMenu.actions()]

    assert options == ["&File Locations", "&Language", "E&xit"]
    assert folders == [
        "O&riginal Voices...",
        "&Cloned Voices...",
        "&Generated Samples...",
        "&Favorite Samples...",
        "&Models...",
        "---",
        "&Open App Folder",
    ]


def desktopOpening(monkeypatch, opens: bool) -> list[Path]:
    opened: list[Path] = []

    class Desktop:
        @staticmethod
        def openUrl(url) -> bool:
            opened.append(Path(url.toLocalFile()))
            return opens

    monkeypatch.setattr(foldersMenu, "QDesktopServices", Desktop)
    return opened


def errorsShown(monkeypatch) -> list[str]:
    shown: list[str] = []
    monkeypatch.setattr(
        mainWindowModule, "showError", lambda parent, title, text: shown.append(text)
    )
    return shown


def testOpenAppFolderShowsItInFileExplorer(qtbot, monkeypatch) -> None:
    mainWindow = openWindow(qtbot)
    opened = desktopOpening(monkeypatch, opens=True)
    shown = errorsShown(monkeypatch)

    mainWindow.foldersMenu.openAction.trigger()

    assert opened == [appConfig.dataRootDir]
    assert shown == []
    assert mainWindow.foldersMenu.openAction.toolTip() == str(appConfig.dataRootDir)


def testAnAppFolderThatWillNotOpenSaysSoInADialog(qtbot, monkeypatch) -> None:
    mainWindow = openWindow(qtbot)
    desktopOpening(monkeypatch, opens=False)
    shown = errorsShown(monkeypatch)

    mainWindow.foldersMenu.openAction.trigger()

    assert shown == [f"Could not open {appConfig.dataRootDir} in File Explorer."]


def testAnAppFolderThatCannotBeCreatedIsNotOpened(qtbot, monkeypatch, tmp_path) -> None:
    mainWindow = openWindow(qtbot)
    opened = desktopOpening(monkeypatch, opens=True)
    shown = errorsShown(monkeypatch)
    (tmp_path / "aFile.txt").write_text("x", encoding="utf-8")
    monkeypatch.setattr(appConfig, "dataRootDir", tmp_path / "aFile.txt" / "App")

    mainWindow.foldersMenu.openAction.trigger()

    assert opened == []
    assert shown and shown[0].startswith(f"Could not open {tmp_path / 'aFile.txt' / 'App'}: ")


def testEachItemShowsTheFolderItUses(qtbot, tmp_path) -> None:
    mainWindow = openWindow(qtbot)
    menu = mainWindow.foldersMenu
    folderService.chooseFolder("voices", tmp_path / "Voices", moveFrom=None)

    menu.refreshToolTips()

    assert menu.folderActions["models"].toolTip() == str(appConfig.modelsDir)
    assert menu.folderActions["voices"].toolTip() == (
        f"{appConfig.voicesDir}\nFrom the next start: {tmp_path / 'Voices'}"
    )


def testRestartingNowSavesTheFolderAndTheMove(qtbot, monkeypatch, tmp_path) -> None:
    mainWindow = openWindow(qtbot)
    (appConfig.recordingsDir / "take.wav").write_bytes(b"RIFF")
    chooseFolder(monkeypatch, mainWindow, tmp_path / "Takes", restartNow)

    mainWindow.foldersMenu.folderActions["recordings"].trigger()

    assert folderService.loadFolder("recordings") == tmp_path / "Takes"
    assert folderService.startupMoves()[0].source == appConfig.recordingsDir
    assert mainWindow.restartRequested
    assert not mainWindow.isVisible()


def testLaterKeepsTheAppOpenAndSaysWhenTheFolderChanges(qtbot, monkeypatch, tmp_path) -> None:
    mainWindow = openWindow(qtbot)
    chooseFolder(monkeypatch, mainWindow, tmp_path / "Models", later, move=False)

    mainWindow.foldersMenu.folderActions["models"].trigger()

    assert mainWindow.isVisible()
    assert "when the app next starts" in mainWindow.statusBar().currentMessage()
    assert folderService.loadFolder("models") == tmp_path / "Models"
    assert folderService.startupMoves() == []  # not moved: they chose to leave it


def testAnOverlappingFolderIsRefusedOnTheStatusBar(qtbot, monkeypatch) -> None:
    mainWindow = openWindow(qtbot)

    def refuse(change):
        raise AssertionError("no question for a folder that cannot be used")

    monkeypatch.setattr(mainWindow.foldersMenu, "askForFolder", lambda kind: appConfig.voicesDir)
    monkeypatch.setattr(mainWindow.foldersMenu, "confirmChange", refuse)

    mainWindow.foldersMenu.folderActions["samples"].trigger()

    assert "overlaps the folder for cloned voices" in mainWindow.statusBar().currentMessage()
    assert folderService.loadFolder("samples") == folderService.defaultFolder("samples")


def testCancellingTheQuestionChangesNothing(qtbot, monkeypatch, tmp_path) -> None:
    mainWindow = openWindow(qtbot)
    chooseFolder(monkeypatch, mainWindow, tmp_path / "Elsewhere", None)

    mainWindow.foldersMenu.folderActions["voices"].trigger()

    assert folderService.loadFolder("voices") == appConfig.voicesDir
    assert mainWindow.isVisible()


def testTheQuestionOffersToMoveWhatIsThere(qtbot, tmp_path) -> None:
    mainWindow = openWindow(qtbot)
    (appConfig.samplesDir / "a.wav").write_bytes(b"RIFF")
    (appConfig.samplesDir / "b.wav").write_bytes(b"RIFF")
    change = folderService.planFolderChange("samples", tmp_path / "New")
    seen: list[str] = []

    def answer() -> None:
        box = QApplication.activeModalWidget()
        seen.append(box.text())
        seen.append(box.checkBox().text())
        seen.extend(button.text() for button in box.buttons())
        next(b for b in box.buttons() if b.text() == "Later").click()

    QTimer.singleShot(0, answer)

    assert mainWindow.foldersMenu.confirmChange(change) == (later, True)
    assert seen[0] == f"Keep generated samples in this folder from now on?\n\n{tmp_path / 'New'}"
    assert seen[1] == "Move the 2 items in the folder used now there too"
    assert sorted(seen[2:]) == ["Cancel", "Later", "Restart Now"]


def testAtStartupTheChosenMoveHappensBeforeTheFoldersAreUsed(qtbot, tmp_path) -> None:
    old = tmp_path / "oldTakes"
    old.mkdir()
    (old / "take.wav").write_bytes(b"RIFF")
    folderService.chooseFolder("recordings", tmp_path / "Takes", moveFrom=old)

    folderMoveDialog.prepareFolders()

    assert (tmp_path / "Takes" / "take.wav").exists()
    assert appConfig.recordingsDir == tmp_path / "Takes"


def testAtStartupWithNothingToMoveNoBoxIsAnnounced(qtbot) -> None:
    """The splash steps aside for a box; with none, it must not blink."""
    announced: list[bool] = []

    folderMoveDialog.prepareFolders(beforeBox=lambda: announced.append(True))

    assert announced == []


def testAtStartupTheOldVoicesFolderBecomesClonedVoices(qtbot) -> None:
    old = appConfig.dataRootDir / "Voices"
    (old / "ma-voix").mkdir(parents=True)
    folderService.settingsService.writeValue("folders/voices", str(old))

    folderMoveDialog.prepareFolders()

    assert appConfig.voicesDir == appConfig.dataRootDir / "Cloned Voices"
    assert (appConfig.voicesDir / "ma-voix").is_dir()
    assert not old.exists()


def testAtStartupAMoveThatFailsKeepsTheOldFolder(qtbot, monkeypatch, tmp_path) -> None:
    old = tmp_path / "oldTakes"
    old.mkdir()
    (old / "take.wav").write_bytes(b"RIFF")
    (tmp_path / "aFile.txt").write_text("x", encoding="utf-8")
    blocked = tmp_path / "aFile.txt" / "Takes"
    folderService.chooseFolder("recordings", blocked, moveFrom=old)
    shown: list[str] = []
    monkeypatch.setattr(
        folderMoveDialog, "showError", lambda parent, title, text: shown.append(text)
    )

    order: list[str] = []
    folderMoveDialog.prepareFolders(beforeBox=lambda: order.append(f"{len(shown)} shown"))

    # Told before anything opens, so the splash is out of the way in time.
    assert order[0] == "0 shown"
    assert shown and "still in" in shown[0]
    assert appConfig.recordingsDir == old
    assert (old / "take.wav").exists()
