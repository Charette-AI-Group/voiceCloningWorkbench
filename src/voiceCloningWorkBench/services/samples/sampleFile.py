"""The details of a spoken sample, kept inside its own WAV file.

A WAV file is a list of chunks, and players skip the ones they do not know.
Two are added after the audio:

- "vcwb": the details as UTF-8 JSON, exactly as the app wrote them. This is
  what the app reads back.
- "LIST"/"INFO": the standard tags. File Explorer shows them as Title (the
  description), Contributing Artists (the voice) and Comments (the text), and
  so do most players. Windows reads them in its own code page, not UTF-8, so
  they are written in it, and a character it lacks becomes "?". The app never
  relies on them, except to read the tags of a WAV that came from elsewhere.

So the details survive Save As, a copy in File Explorer, or a move to
another computer: there is no second file to lose.
"""

from __future__ import annotations

import json
import locale
import logging
import os
import struct
from pathlib import Path

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.spokenSample import SampleDetails
from voiceCloningWorkBench.services.translationService import tr

logger = logging.getLogger(__name__)

detailsChunk = b"vcwb"
listChunk = b"LIST"
infoType = b"INFO"
# INFO tag -> the SampleDetails field it shows.
infoTags = {
    b"INAM": "description",
    b"IART": "voiceName",
    b"ICMT": "text",
    b"ICRD": "createdAt",
}
softwareTag = b"ISFT"
headerSize = 12
chunkHeaderSize = 8


class NotAWavFile(ValueError):
    pass


def windowsEncoding() -> str:
    """The code page File Explorer reads INFO tags in: cp1252 for French or English."""
    return locale.getencoding()


def chunk(chunkId: bytes, data: bytes) -> bytes:
    padding = b"\0" if len(data) % 2 else b""
    return chunkId + struct.pack("<I", len(data)) + data + padding


def splitChunks(raw: bytes) -> list[tuple[bytes, bytes]]:
    """The chunks of a whole WAV file, in order. Raises NotAWavFile."""
    if len(raw) < headerSize or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise NotAWavFile(tr("It is not a WAV file."))
    chunks: list[tuple[bytes, bytes]] = []
    position = headerSize
    while position + chunkHeaderSize <= len(raw):
        chunkId = raw[position : position + 4]
        (size,) = struct.unpack("<I", raw[position + 4 : position + 8])
        start = position + chunkHeaderSize
        if start + size > len(raw):
            # Rewriting it would cut audio off, or make up some that is not there.
            raise NotAWavFile(tr("It is incomplete: the file ends sooner than its header says."))
        chunks.append((chunkId, raw[start : start + size]))
        position = start + size + size % 2
    return chunks


def isOurs(chunkId: bytes, data: bytes) -> bool:
    return chunkId == detailsChunk or (chunkId == listChunk and data[:4] == infoType)


def infoChunk(details: SampleDetails) -> bytes:
    encoding = windowsEncoding()
    body = infoType
    values = [(tag, getattr(details, name)) for tag, name in infoTags.items()]
    values.append((softwareTag, appConfig.appName))
    for tag, value in values:
        if value:
            # Zero-terminated, as Windows and most players expect.
            body += chunk(tag, value.encode(encoding, errors="replace") + b"\0")
    return chunk(listChunk, body)


def writeDetails(path: Path, details: SampleDetails) -> None:
    """Store details in the WAV file at path, replacing any it had.

    Raises NotAWavFile, or OSError if the file cannot be read or replaced; on
    Windows that includes a file still open in a player.
    """
    chunks = splitChunks(path.read_bytes())
    kept = [(chunkId, data) for chunkId, data in chunks if not isOurs(chunkId, data)]
    detailsJson = json.dumps(details.toDict(), ensure_ascii=False).encode("utf-8")
    body = b"WAVE" + b"".join(chunk(chunkId, data) for chunkId, data in kept)
    body += chunk(detailsChunk, detailsJson) + infoChunk(details)
    temporary = path.with_name(path.name + ".partial")
    try:
        temporary.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def readInfoTags(data: bytes) -> dict[str, str]:
    values: dict[str, str] = {}
    position = 4
    while position + chunkHeaderSize <= len(data):
        tag = data[position : position + 4]
        (size,) = struct.unpack("<I", data[position + 4 : position + 8])
        raw = data[position + 8 : position + 8 + size].split(b"\0", 1)[0]
        if tag in infoTags:
            values[infoTags[tag]] = raw.decode(windowsEncoding(), errors="replace").strip()
        position += chunkHeaderSize + size + size % 2
    return values


def readDetails(path: Path) -> tuple[SampleDetails, float]:
    """The details stored in a WAV file, and how many seconds it lasts.

    Reads only the small chunks, skipping over the audio. A file without
    details gives empty ones; a file that is not a WAV raises NotAWavFile.
    """
    ours: SampleDetails | None = None
    tags: dict[str, str] = {}
    byteRate = dataSize = 0
    with path.open("rb") as file:
        header = file.read(headerSize)
        if len(header) < headerSize or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
            raise NotAWavFile(tr("It is not a WAV file."))
        while len(chunkHeader := file.read(chunkHeaderSize)) == chunkHeaderSize:
            chunkId = chunkHeader[:4]
            (size,) = struct.unpack("<I", chunkHeader[4:])
            if chunkId == b"data":
                dataSize = size
                file.seek(size + size % 2, os.SEEK_CUR)
                continue
            data = file.read(size)
            file.seek(size % 2, os.SEEK_CUR)
            if chunkId == b"fmt " and len(data) >= 12:
                (byteRate,) = struct.unpack("<I", data[8:12])
            elif chunkId == detailsChunk:
                ours = parseDetails(data, path)
            elif chunkId == listChunk and data[:4] == infoType:
                tags = readInfoTags(data)
    seconds = dataSize / byteRate if byteRate else 0.0
    return ours or SampleDetails(**tags), seconds


def parseDetails(data: bytes, path: Path) -> SampleDetails | None:
    try:
        loaded = json.loads(data.decode("utf-8"))
    except ValueError as exc:
        logger.warning("Ignored unreadable sample details in %s: %s", path, exc)
        return None
    return SampleDetails.fromDict(loaded) if isinstance(loaded, dict) else None
