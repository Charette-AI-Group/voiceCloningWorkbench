"""A sample spoken in a cloned voice, and what it says about itself."""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class SampleDetails:
    """Kept inside the sample's WAV file, so they go wherever the file goes."""

    text: str = ""
    description: str = ""
    voiceName: str = ""
    voiceId: str = ""
    engineId: str = ""
    language: str = ""
    # ISO 8601 to the second, local time: "2026-12-16T09:42:08".
    createdAt: str = ""

    def toDict(self) -> dict[str, str]:
        return {field.name: getattr(self, field.name) for field in fields(self)}

    @classmethod
    def fromDict(cls, data: dict[str, object]) -> SampleDetails:
        known = {field.name for field in fields(cls)}
        return cls(**{key: str(value) for key, value in data.items() if key in known})


@dataclass(frozen=True)
class SpokenSample:
    path: Path
    details: SampleDetails
    durationSeconds: float = 0.0
    # In Favorite Samples, kept by the user, rather than in Generated Samples.
    favorite: bool = False

    @property
    def name(self) -> str:
        return self.path.name
