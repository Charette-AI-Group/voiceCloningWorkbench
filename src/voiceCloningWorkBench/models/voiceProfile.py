"""A trained voice, and the requests that make and use one."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from voiceCloningWorkBench.models.recording import Recording

profileFileName = "profile.json"


@dataclass
class VoiceProfile:
    name: str
    engineId: str
    folder: Path
    language: str
    device: str
    createdAt: str
    referenceSeconds: float
    sourceRecordings: list[str] = field(default_factory=list)
    # Engine-specific file names and values, e.g. a transcript.
    engineData: dict[str, str] = field(default_factory=dict)

    @property
    def voiceId(self) -> str:
        return self.folder.name

    def toDict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "engineId": self.engineId,
            "language": self.language,
            "device": self.device,
            "createdAt": self.createdAt,
            "referenceSeconds": self.referenceSeconds,
            "sourceRecordings": list(self.sourceRecordings),
            "engineData": dict(self.engineData),
        }

    @classmethod
    def fromDict(cls, data: dict[str, object], folder: Path) -> VoiceProfile:
        return cls(
            name=str(data["name"]),
            engineId=str(data["engineId"]),
            folder=folder,
            language=str(data.get("language", "en")),
            device=str(data.get("device", "cpu")),
            createdAt=str(data.get("createdAt", "")),
            referenceSeconds=float(data.get("referenceSeconds", 0.0)),
            sourceRecordings=[str(item) for item in data.get("sourceRecordings", [])],
            engineData={str(k): str(v) for k, v in dict(data.get("engineData", {})).items()},
        )


@dataclass(frozen=True)
class TrainingRequest:
    voiceName: str
    engineId: str
    device: str
    language: str
    recordings: tuple[Recording, ...]
    licenseAccepted: bool = False

    @property
    def totalSeconds(self) -> float:
        return sum(recording.durationSeconds for recording in self.recordings)


@dataclass(frozen=True)
class SynthesisRequest:
    profile: VoiceProfile
    text: str
    language: str
    device: str
    outputPath: Path
    licenseAccepted: bool = False
