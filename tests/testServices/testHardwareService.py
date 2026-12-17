"""Tests for hardware detection, with no real torch or GPU involved."""

from __future__ import annotations

from types import SimpleNamespace

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.hardware import DeviceKind, cpuDeviceId
from voiceCloningWorkBench.services.hardware.hardwareService import (
    detectHardware,
    parseNvidiaSmi,
    torchInstallCommand,
)


def fakeTorch(gpus: list[tuple[str, int]], cuda: str | None = "13.2"):
    properties = [SimpleNamespace(name=name, total_memory=memory) for name, memory in gpus]
    return SimpleNamespace(
        __version__="2.15.0",
        version=SimpleNamespace(cuda=cuda),
        cuda=SimpleNamespace(
            is_available=lambda: bool(gpus),
            device_count=lambda: len(gpus),
            get_device_properties=lambda index: properties[index],
        ),
    )


def testATorchGpuIsOfferedFirstAndChosenByDefault() -> None:
    info = detectHardware(lambda: fakeTorch([("NVIDIA TITAN RTX", 24 * 1024**3)]), lambda: None)

    assert [d.deviceId for d in info.devices] == ["cuda:0", cpuDeviceId]
    assert info.devices[0].kind is DeviceKind.cuda
    assert info.devices[0].memoryGb == 24
    assert info.bestDeviceId == "cuda:0"
    assert info.torchVersion == "2.15.0"
    assert info.notes == ()


def testWithoutTorchTheGpuIsShownButNotUsable() -> None:
    info = detectHardware(lambda: None, lambda: "NVIDIA TITAN RTX, 24576\n")

    gpu = info.devices[0]
    assert gpu.name == "NVIDIA TITAN RTX"
    assert not gpu.usable
    assert info.bestDeviceId == cpuDeviceId
    # The advice names the CUDA build, since there is a GPU to use it.
    assert appConfig.torchCudaInstallCommand in info.notes[0]
    assert "Install PyTorch" in info.notes[0]
    assert torchInstallCommand(info) == appConfig.torchCudaInstallCommand


def testACpuOnlyTorchWithAGpuPresentSaysHowToFixIt() -> None:
    info = detectHardware(lambda: fakeTorch([], cuda=None), lambda: "RTX 4090, 24564\n")

    assert not info.devices[0].usable
    assert "without CUDA" in info.notes[0]
    # Plain pip install would see torch installed and leave it: it has to be replaced.
    assert torchInstallCommand(info) == appConfig.torchCudaReplaceCommand
    assert "--force-reinstall --no-deps" in info.notes[0]


def testNoGpuAnywhereMeansCpuOnly() -> None:
    info = detectHardware(lambda: fakeTorch([], cuda=None), lambda: None)

    assert [d.deviceId for d in info.devices] == [cpuDeviceId]
    assert "No NVIDIA GPU" in info.notes[0]


def testNvidiaSmiOutputIsParsedForNameAndMemory() -> None:
    assert parseNvidiaSmi("A, 8192\nB, n/a\n\n") == [("A", 8.0), ("B", None)]
    assert parseNvidiaSmi(None) == []


def testInstallPyTorchGetsTheBuildThisComputerShouldHave() -> None:
    """None when there is nothing to install; the CPU build when there is no GPU."""
    noGpu = detectHardware(lambda: None, lambda: None)
    working = detectHardware(lambda: fakeTorch([("RTX 4090", 24 * 1024**3)]), lambda: None)
    cpuOnly = detectHardware(lambda: fakeTorch([], cuda=None), lambda: None)

    assert torchInstallCommand(noGpu) == appConfig.torchCpuInstallCommand
    assert torchInstallCommand(working) is None
    assert torchInstallCommand(cpuOnly) is None
