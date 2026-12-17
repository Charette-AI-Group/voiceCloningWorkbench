"""Tests for the Chatterbox adapter that need no model download."""

from __future__ import annotations

import sys
import types

import pytest

from voiceCloningWorkBench.services.cloning.jobContext import JobContext
from voiceCloningWorkBench.services.engines import installService
from voiceCloningWorkBench.services.engines.chatterboxEngine import (
    ChatterboxEngine,
    chatterboxInfo,
    kernelsClash,
)
from voiceCloningWorkBench.services.engines.xttsEngine import transformersRange


def chatterboxFailingWith(monkeypatch, error: Exception) -> None:
    """Importing Chatterbox raises error, as transformers 5.2.0 does beside a new kernels."""

    class Failing(types.ModuleType):
        def __getattr__(self, name: str):
            raise error

    monkeypatch.setitem(sys.modules, "chatterbox", types.ModuleType("chatterbox"))
    monkeypatch.setitem(sys.modules, "chatterbox.mtl_tts", Failing("chatterbox.mtl_tts"))


def testAKernelsPackageTooNewForChatterboxIsExplained(monkeypatch) -> None:
    """Regression: training failed with only "Either a revision or a version must be specified."."""
    chatterboxFailingWith(monkeypatch, ValueError(kernelsClash))
    versions = {"kernels": "0.19.1", "transformers": "5.2.0"}
    monkeypatch.setattr("importlib.metadata.version", lambda name: versions[name])

    with pytest.raises(RuntimeError) as caught:
        ChatterboxEngine().loadModel("cuda:0", JobContext())

    message = str(caught.value)
    assert "the kernels package installed here (0.19.1)" in message
    assert "too new for transformers 5.2.0" in message
    assert message.endswith("then restart the app:\n\npip uninstall kernels")


def testOtherFailuresAreLeftAsTheyAre(monkeypatch) -> None:
    chatterboxFailingWith(monkeypatch, ValueError("Something else went wrong."))

    with pytest.raises(ValueError, match="Something else went wrong."):
        ChatterboxEngine().loadModel("cuda:0", JobContext())


def testItsInstallPutsBackTheTransformersXttsNeeds() -> None:
    """Regression: installing Chatterbox left transformers 5.2.0, and XTTS-v2 stopped.

    Chatterbox pins 5.2.0 but runs on XTTS-v2's range, so its install ends by putting
    that range back, whichever of the two was installed first.
    """
    steps = installService.installSteps(chatterboxInfo.installCommand)

    assert steps[0] == "pip install chatterbox-tts==0.1.7"
    assert steps[-1] == f'pip install "transformers{transformersRange}"'
