"""The spoken samples on the Test Voice tab: Generated Samples and Favorite Samples.

Generated Samples fills up by itself with every sample the app speaks.
Favorite Samples is the user's own, for the ones worth keeping; Save As
starts there.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

from voiceCloningWorkBench.models.spokenSample import SampleDetails, SpokenSample
from voiceCloningWorkBench.models.voiceProfile import SynthesisRequest
from voiceCloningWorkBench.services.samples.sampleFile import NotAWavFile, readDetails, writeDetails

logger = logging.getLogger(__name__)

# Characters Windows does not allow in a file name.
unsafeCharacters = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
maxNameLength = 80


def detailsFor(request: SynthesisRequest, now: datetime | None = None) -> SampleDetails:
    profile = request.profile
    return SampleDetails(
        text=request.text.strip(),
        voiceName=profile.name,
        voiceId=profile.voiceId,
        engineId=profile.engineId,
        language=request.language,
        createdAt=(now or datetime.now()).isoformat(timespec="seconds"),
    )


def labelSample(request: SynthesisRequest) -> None:
    """Write what was said, and by which voice, into the sample just spoken.

    Never fails the job: a sample without its details still plays.
    """
    try:
        writeDetails(request.outputPath, detailsFor(request))
    except (OSError, NotAWavFile) as exc:
        logger.warning("Could not store the details in %s: %s", request.outputPath, exc)


def loadSample(path: Path, favorite: bool = False) -> SpokenSample | None:
    try:
        details, seconds = readDetails(path)
    except (OSError, NotAWavFile) as exc:
        logger.info("Left %s out of the samples: %s", path, exc)
        return None
    if not details.createdAt:
        # From elsewhere, or spoken before samples carried their details.
        try:
            modified = datetime.fromtimestamp(path.stat().st_mtime)
        except OSError:
            modified = None
        if modified is not None:
            details = SampleDetails(
                **{**details.toDict(), "createdAt": modified.isoformat(timespec="seconds")}
            )
    return SpokenSample(path, details, seconds, favorite)


def listSamples(samplesDir: Path, favoritesDir: Path) -> list[SpokenSample]:
    """Every WAV in both folders, newest first."""
    samples: list[SpokenSample] = []
    for folder, favorite in ((samplesDir, False), (favoritesDir, True)):
        try:
            paths = sorted(folder.glob("*.wav"))
        except OSError:
            continue
        for path in paths:
            sample = loadSample(path, favorite)
            if sample is not None:
                samples.append(sample)
    samples.sort(key=lambda sample: (sample.details.createdAt, sample.name), reverse=True)
    return samples


def describeSample(sample: SpokenSample, description: str) -> SpokenSample:
    """Store a new description in the sample's file. Raises OSError or NotAWavFile."""
    description = " ".join(description.split())
    details = SampleDetails(**{**sample.details.toDict(), "description": description})
    writeDetails(sample.path, details)
    return SpokenSample(sample.path, details, sample.durationSeconds, sample.favorite)


def deleteSample(sample: SpokenSample) -> None:
    sample.path.unlink()


def favoriteFileName(sample: SpokenSample) -> str:
    """What Save As suggests: the description, if there is one, else the file's own name."""
    name = " ".join(unsafeCharacters.sub(" ", sample.details.description).split())
    name = name[:maxNameLength].rstrip(" .")
    return f"{name}.wav" if name else sample.name
