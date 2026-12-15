"""The processors a model could run on."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

cpuDeviceId = "cpu"


class DeviceKind(StrEnum):
    cpu = "cpu"
    cuda = "cuda"


@dataclass(frozen=True)
class ComputeDevice:
    deviceId: str
    kind: DeviceKind
    name: str
    memoryGb: float | None = None
    # A GPU can be present but unusable, e.g. when PyTorch has no CUDA build.
    usable: bool = True

    @property
    def label(self) -> str:
        if self.kind is DeviceKind.cpu:
            return f"CPU - {self.name}"
        memory = f", {self.memoryGb:.0f} GB" if self.memoryGb else ""
        return f"GPU - {self.name}{memory}"


@dataclass(frozen=True)
class HardwareInfo:
    cpuName: str
    cpuCores: int
    torchVersion: str | None = None
    cudaVersion: str | None = None
    devices: tuple[ComputeDevice, ...] = ()
    # Plain advice for the user, e.g. how to get the GPU working.
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def usableDevices(self) -> tuple[ComputeDevice, ...]:
        return tuple(device for device in self.devices if device.usable)

    @property
    def bestDeviceId(self) -> str:
        for device in self.usableDevices:
            if device.kind is DeviceKind.cuda:
                return device.deviceId
        return cpuDeviceId

    def device(self, deviceId: str) -> ComputeDevice | None:
        return next((d for d in self.devices if d.deviceId == deviceId), None)
