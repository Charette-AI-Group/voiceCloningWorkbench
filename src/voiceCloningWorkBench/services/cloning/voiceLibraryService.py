"""The folder of trained voices: one subfolder each, with a profile.json."""

from __future__ import annotations

import json
import logging
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

from voiceCloningWorkBench.models.voiceProfile import VoiceProfile, profileFileName
from voiceCloningWorkBench.services.translationService import tr

logger = logging.getLogger(__name__)

maxSlugLength = 40


def slugify(name: str) -> str:
    """A folder name: accents dropped rather than the letters they sit on."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return slug[:maxSlugLength].rstrip("-") or "voice"


def newSamplePath(samplesDir: Path, profile: VoiceProfile, now: datetime | None = None) -> Path:
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    path = samplesDir / f"{profile.voiceId}-{stamp}.wav"
    counter = 2
    while path.exists():
        path = samplesDir / f"{profile.voiceId}-{stamp}-{counter}.wav"
        counter += 1
    return path


class VoiceLibrary:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def listVoices(self) -> list[VoiceProfile]:
        """Newest first. A folder whose profile cannot be read is skipped."""
        if not self.folder.exists():
            return []
        voices: list[VoiceProfile] = []
        for profilePath in self.folder.glob(f"*/{profileFileName}"):
            try:
                data = json.loads(profilePath.read_text(encoding="utf-8"))
                voices.append(VoiceProfile.fromDict(data, profilePath.parent))
            except (OSError, ValueError, KeyError, TypeError) as exc:
                logger.warning("Skipping unreadable voice %s: %s", profilePath, exc)
        return sorted(voices, key=lambda voice: voice.createdAt, reverse=True)

    def createVoiceFolder(self, name: str) -> Path:
        slug = slugify(name)
        folder = self.folder / slug
        counter = 2
        while folder.exists():
            folder = self.folder / f"{slug}-{counter}"
            counter += 1
        folder.mkdir(parents=True)
        return folder

    def saveProfile(self, profile: VoiceProfile) -> None:
        path = profile.folder / profileFileName
        path.write_text(json.dumps(profile.toDict(), indent=2), encoding="utf-8")

    def deleteVoice(self, profile: VoiceProfile) -> None:
        folder = profile.folder.resolve()
        if folder.parent != self.folder.resolve():
            # Never remove anything this library did not create.
            raise ValueError(tr("{path} is not inside the voice library.").format(path=folder))
        shutil.rmtree(folder)
