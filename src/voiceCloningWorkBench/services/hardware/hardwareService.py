"""Finding out what the models can run on.

PyTorch is what actually runs them, so it is asked first. When it is missing,
or built without CUDA, nvidia-smi still tells us a GPU is there, which lets
the app say how to use it instead of quietly offering only the CPU.

Importing torch takes seconds; call this from a worker thread.
"""

from __future__ import annotations

import importlib
import logging
import os
import platform
import subprocess
import sys
from collections.abc import Callable, Sequence
from types import ModuleType

from voiceCloningWorkBench import appConfig
from voiceCloningWorkBench.models.hardware import (
    ComputeDevice,
    DeviceKind,
    HardwareInfo,
    cpuDeviceId,
)
from voiceCloningWorkBench.services.translationService import tr

logger = logging.getLogger(__name__)

nvidiaSmiTimeoutSeconds = 5


def loadTorch() -> ModuleType | None:
    try:
        return importlib.import_module("torch")
    except Exception as exc:  # noqa: BLE001 - a broken install is still "no torch"
        logger.info("PyTorch is not available: %s", exc)
        return None


def runNvidiaSmi() -> str | None:
    """CSV lines of name, memory in MiB; None when there is no NVIDIA driver."""
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=nvidiaSmiTimeoutSeconds,
            creationflags=flags,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.info("nvidia-smi not available: %s", exc)
        return None
    return result.stdout if result.returncode == 0 else None


def cpuName() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            )
            with key:
                return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    return platform.processor() or platform.machine() or tr("Unknown processor")


def parseNvidiaSmi(output: str | None) -> list[tuple[str, float | None]]:
    gpus: list[tuple[str, float | None]] = []
    for line in (output or "").splitlines():
        name, _, memory = line.partition(",")
        if not name.strip():
            continue
        try:
            memoryGb: float | None = float(memory.strip()) / 1024
        except ValueError:
            memoryGb = None
        gpus.append((name.strip(), memoryGb))
    return gpus


def torchGpus(torch: ModuleType) -> list[ComputeDevice]:
    devices: list[ComputeDevice] = []
    try:
        if not torch.cuda.is_available():
            return devices
        for index in range(torch.cuda.device_count()):
            properties = torch.cuda.get_device_properties(index)
            devices.append(
                ComputeDevice(
                    deviceId=f"cuda:{index}",
                    kind=DeviceKind.cuda,
                    name=properties.name,
                    memoryGb=properties.total_memory / 1024**3,
                )
            )
    except Exception as exc:  # noqa: BLE001 - a driver fault means CPU only
        logger.warning("CUDA query failed: %s", exc)
    return devices


def detectHardware(
    torchLoader: Callable[[], ModuleType | None] = loadTorch,
    nvidiaSmi: Callable[[], str | None] = runNvidiaSmi,
) -> HardwareInfo:
    cpu = ComputeDevice(deviceId=cpuDeviceId, kind=DeviceKind.cpu, name=cpuName())
    torch = torchLoader()
    notes: list[str] = []
    gpus: list[ComputeDevice] = torchGpus(torch) if torch is not None else []
    if not gpus:
        # Nothing PyTorch can use; see whether there is a GPU it could.
        for index, (name, memoryGb) in enumerate(parseNvidiaSmi(nvidiaSmi())):
            gpus.append(
                ComputeDevice(
                    deviceId=f"cuda:{index}",
                    kind=DeviceKind.cuda,
                    name=name,
                    memoryGb=memoryGb,
                    usable=False,
                )
            )
    command = torchCommandFor(torch is not None, gpus)
    if torch is None:
        notes.append(
            tr(
                "PyTorch is not installed, so no model can run yet. Install PyTorch, at the "
                "top of this tab, runs:\n{command}"
            ).format(command=command)
        )
    elif command:
        notes.append(
            tr(
                "An NVIDIA GPU is present but this PyTorch was built without CUDA. To train "
                "on the GPU, press Install PyTorch below, which replaces it by running:\n"
                "{command}"
            ).format(command=command)
        )
    elif not gpus:
        notes.append(tr("No NVIDIA GPU was found. Models will run on the CPU, more slowly."))

    return HardwareInfo(
        cpuName=cpu.name,
        cpuCores=os.cpu_count() or 1,
        torchVersion=getattr(torch, "__version__", None) if torch is not None else None,
        cudaVersion=getattr(getattr(torch, "version", None), "cuda", None) if torch else None,
        devices=(*gpus, cpu),
        notes=tuple(notes),
    )


def torchCommandFor(torchInstalled: bool, gpus: Sequence[ComputeDevice]) -> str | None:
    """The pip command that gets this computer the PyTorch it should have, if any.

    The CUDA build where there is an NVIDIA GPU, else the CPU one; and with a
    GPU that the installed PyTorch cannot use, the CUDA build in its place.
    """
    if not torchInstalled:
        return appConfig.torchCudaInstallCommand if gpus else appConfig.torchCpuInstallCommand
    if gpus and not any(gpu.usable for gpu in gpus):
        return appConfig.torchCudaReplaceCommand
    return None


def torchInstallCommand(info: HardwareInfo) -> str | None:
    """What Install PyTorch runs on the computer `info` describes; None if nothing to do."""
    gpus = [device for device in info.devices if device.kind is DeviceKind.cuda]
    return torchCommandFor(info.torchVersion is not None, gpus)


def describeDevice(device: ComputeDevice) -> str:
    """How a device is named on screen: "GPU - NVIDIA TITAN RTX, 24 GB"."""
    if device.kind is DeviceKind.cpu:
        return tr("CPU - {name}").format(name=device.name)
    if device.memoryGb:
        return tr("GPU - {name}, {memory} GB").format(
            name=device.name, memory=f"{device.memoryGb:.0f}"
        )
    return tr("GPU - {name}").format(name=device.name)
