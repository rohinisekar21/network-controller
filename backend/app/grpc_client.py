"""gRPC implementation of DeviceClient: every call goes to <device ip>:<DEVICE_GRPC_PORT>."""
import logging

import grpc

import device_pb2 as pb
import device_pb2_grpc

from .device_client import (AppliedConfig, ApplyResult, DeviceConfig, DeviceInfo,
                            DeviceRejectedError, DeviceUnreachableError)

log = logging.getLogger("controller.grpc")


class GrpcDeviceClient:
    def __init__(self, port: int, timeout_seconds: float):
        self.port = port
        self.timeout = timeout_seconds

    def _call(self, ip: str, method: str, request):
        """Open a channel, make one call with a timeout, and translate gRPC errors."""
        target = f"{ip}:{self.port}"
        try:
            with grpc.insecure_channel(target) as channel:
                stub = device_pb2_grpc.DeviceServiceStub(channel)
                return getattr(stub, method)(request, timeout=self.timeout)
        except grpc.RpcError as exc:
            code, details = exc.code(), exc.details()
            log.warning("gRPC %s to %s failed: %s %s", method, target, code.name, details)
            if code == grpc.StatusCode.INVALID_ARGUMENT:
                raise DeviceRejectedError(details) from exc
            if code == grpc.StatusCode.DEADLINE_EXCEEDED:
                raise DeviceUnreachableError(f"no response within {self.timeout:g}s") from exc
            raise DeviceUnreachableError(f"could not connect to {target} ({code.name})") from exc

    def get_device_info(self, ip: str) -> DeviceInfo:
        reply = self._call(ip, "GetDeviceInfo", pb.GetDeviceInfoRequest())
        return DeviceInfo(reply.device_id, reply.device_type, reply.firmware_version)

    def apply_configuration(self, ip: str, config: DeviceConfig, version: int) -> ApplyResult:
        request = pb.ApplyConfigurationRequest(
            config=pb.DeviceConfig(ssid=config.ssid, vlan_id=config.vlan_id,
                                   mac_address=config.mac_address),
            version=version,
        )
        reply = self._call(ip, "ApplyConfiguration", request)
        return ApplyResult(applied_version=reply.applied_version, updated_at=reply.updated_at)

    def get_configuration(self, ip: str) -> AppliedConfig:
        reply = self._call(ip, "GetConfiguration", pb.GetConfigurationRequest())
        if reply.version == 0:
            return AppliedConfig(config=None, version=0, updated_at=None)
        return AppliedConfig(
            config=DeviceConfig(reply.config.ssid, reply.config.vlan_id, reply.config.mac_address),
            version=reply.version,
            updated_at=reply.updated_at or None,
        )

    def echo(self, ip: str, message: str) -> str:
        return self._call(ip, "Echo", pb.EchoRequest(message=message)).device_id
