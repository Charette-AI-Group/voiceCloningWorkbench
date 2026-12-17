"""The folder of trained voices: one subfolder each, with a profile.json."""

from __future__ import annotations

import json
import logging
import re
import shutil
import unicodedata
from collections.abc import Iterable
from dataclasses import replace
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


def nameKey(name: str) -> str:
    """Two names a person would call the same: capitals and spacing aside."""
    return " ".join(name.split()).casefold()


def uniqueVoiceName(name: str, taken: Iterable[str]) -> str:
    """The name if no voice has it yet, else the next free number: My Voice 2, 3...

    A name that already ends in a number counts on from it, so "My Voice 2"
    becomes "My Voice 3" rather than "My Voice 2 2".
    """
    name = " ".join(name.split())
    used = {nameKey(other) for other in taken}
    if nameKey(name) not in used:
        return name
    numbered = re.fullmatch(r"(.*\S)\s+(\d+)", name)
    base, number = (numbered.group(1), int(numbered.group(2))) if numbered else (name, 1)
    while True:
        number += 1
        candidate = f"{base} {number}"
        if nameKey(candidate) not in used:
            return candidate


def renameProblem(newName: str, otherNames: Iterable[str]) -> str | None:
    """Why a voice cannot take this name, or None. otherNames leaves out its own."""
    name = " ".join(newName.split())
    if not name:
        return tr("Type a name for the voice.")
    if nameKey(name) in {nameKey(other) for other in otherNames}:
        return tr('Another voice is already called "{name}".').format(name=name)
    return None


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

    def voiceNames(self) -> list[str]:
        return [voice.name for voice in self.listVoices()]

    def freeFolder(self, name: str) -> Path:
        """A folder for this name that no voice uses yet: my-voice, my-voice-2..."""
        slug = slugify(name)
        folder = self.folder / slug
        counter = 2
        while folder.exists():
            folder = self.folder / f"{slug}-{counter}"
            counter += 1
        return folder

    def createVoiceFolder(self, name: str) -> Path:
        folder = self.freeFolder(name)
        folder.mkdir(parents=True)
        return folder

    def renameVoice(self, profile: VoiceProfile, newName: str) -> VoiceProfile:
        """Give a voice a new name, and its folder one to match where Windows allows.

        The folder is only tidiness: if it cannot be moved, because something
        has it open, the voice keeps its old folder and still takes the name.
        Raises OSError if the new name cannot be saved.
        """
        name = " ".join(newName.split())
        folder = profile.folder
        if not re.fullmatch(rf"{re.escape(slugify(name))}(-\d+)?", folder.name):
            target = self.freeFolder(name)
            try:
                folder = folder.rename(target)
            except OSError as exc:
                logger.warning("Kept %s for the renamed voice: %s", folder, exc)
        renamed = replace(profile, name=name, folder=folder)
        self.saveProfile(renamed)
        return renamed

    def saveProfile(self, profile: VoiceProfile) -> None:
        path = profile.folder / profileFileName
        path.write_text(json.dumps(profile.toDict(), indent=2), encoding="utf-8")

    def deleteVoice(self, profile: VoiceProfile) -> None:
        folder = profile.folder.resolve()
        if folder.parent != self.folder.resolve():
            # Never remove anything this library did not create.
            raise ValueError(tr("{path} is not inside the voice library.").format(path=folder))
        shutil.rmtree(folder)
