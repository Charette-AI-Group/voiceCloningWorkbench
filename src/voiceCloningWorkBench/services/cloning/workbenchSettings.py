"""Choices remembered between sessions: model, device, recording length and volume."""

from __future__ import annotations

import hashlib

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.recording import DurationUnit
from voiceCloningWorkBench.services import settingsService
from voiceCloningWorkBench.services.engines.engineRegistry import defaultEngineId
from voiceCloningWorkBench.services.recording.inputLevel import clampVolume

engineKey = "workbench/engineId"
deviceKey = "workbench/deviceId"
recordAmountKey = "workbench/recordAmount"
recordUnitKey = "workbench/recordUnit"


def licenseKey(engineId: str) -> str:
    return f"licenses/{engineId}"


def languageKey(engineId: str) -> str:
    return f"languages/{engineId}"


def volumeKey(microphoneId: bytes) -> str:
    """One per microphone: a headset and a webcam need very different volumes.

    Hashed, because Windows' device ids are long and full of braces and dots.
    """
    return f"recordVolume/{hashlib.sha1(microphoneId).hexdigest()[:16]}"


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


def loadRecordVolume(microphoneId: bytes | None) -> int:
    """The recording volume in dB last chosen for this microphone; 0 if none."""
    if not microphoneId:
        return 0
    try:
        return clampVolume(float(readText(volumeKey(microphoneId), "0")))
    except ValueError:
        return 0


def saveRecordVolume(microphoneId: bytes | None, volumeDb: int) -> None:
    if microphoneId:
        settingsService.writeValue(volumeKey(microphoneId), clampVolume(volumeDb))


def isLicenseAccepted(engineId: str) -> bool:
    return readText(licenseKey(engineId), "false").lower() == "true"


def setLicenseAccepted(engineId: str, accepted: bool) -> None:
    settingsService.writeValue(licenseKey(engineId), "true" if accepted else "false")


def loadLanguage(engineId: str, default: str) -> str:
    return readText(languageKey(engineId), default)


def saveLanguage(engineId: str, language: str) -> None:
    settingsService.writeValue(languageKey(engineId), language)
