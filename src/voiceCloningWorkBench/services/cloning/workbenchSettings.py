"""Choices remembered between sessions: model, device, recording length."""

from __future__ import annotations

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.recording import DurationUnit
from voiceCloningWorkBench.services import settingsService
from voiceCloningWorkBench.services.engines.engineRegistry import defaultEngineId

engineKey = "workbench/engineId"
deviceKey = "workbench/deviceId"
recordAmountKey = "workbench/recordAmount"
recordUnitKey = "workbench/recordUnit"


def licenseKey(engineId: str) -> str:
    return f"licenses/{engineId}"


def languageKey(engineId: str) -> str:
    return f"languages/{engineId}"


def readText(key: str, default: str) -> str:
    value = settingsService.openSettings().value(key, default)
    return str(value) if value is not None else default


def loadEngineId() -> str:
    return readText(engineKey, defaultEngineId)


def saveEngineId(engineId: str) -> None:
    settingsService.writeValue(engineKey, engineId)


def loadDeviceId() -> str:
    """Empty when the user never chose, meaning: the best one found."""
    return readText(deviceKey, "")


def saveDeviceId(deviceId: str) -> None:
    settingsService.writeValue(deviceKey, deviceId)


def loadRecordDuration() -> tuple[int, DurationUnit]:
    try:
        unit = DurationUnit(readText(recordUnitKey, appConfig.defaultRecordUnit))
    except ValueError:
        unit = DurationUnit(appConfig.defaultRecordUnit)
    try:
        amount = int(readText(recordAmountKey, str(appConfig.defaultRecordAmount)))
    except ValueError:
        amount = appConfig.defaultRecordAmount
    return max(1, amount), unit


def saveRecordDuration(amount: int, unit: DurationUnit) -> None:
    settingsService.writeValue(recordAmountKey, amount)
    settingsService.writeValue(recordUnitKey, unit.value)


def isLicenseAccepted(engineId: str) -> bool:
    return readText(licenseKey(engineId), "false").lower() == "true"


def setLicenseAccepted(engineId: str, accepted: bool) -> None:
    settingsService.writeValue(licenseKey(engineId), "true" if accepted else "false")


def loadLanguage(engineId: str, default: str) -> str:
    return readText(languageKey(engineId), default)


def saveLanguage(engineId: str, language: str) -> None:
    settingsService.writeValue(languageKey(engineId), language)
