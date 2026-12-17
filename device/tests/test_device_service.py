"""Tests for the device's gRPC service and its SQLite storage."""
import grpc
import pytest

import device_pb2 as pb
from app.config import get_settings
from app.storage import DeviceStore


def config(ssid="Office", vlan_id=20, mac="aa:bb:cc:dd:ee:ff"):
    return pb.DeviceConfig(ssid=ssid, vlan_id=vlan_id, mac_address=mac)


def test_get_device_info_returns_identity(stub):
    info = stub.GetDeviceInfo(pb.GetDeviceInfoRequest(), timeout=5)
    assert info.device_id == "device-test"
    assert info.device_type == "access-point"


def test_new_device_has_no_configuration(stub):
    current = stub.GetConfiguration(pb.GetConfigurationRequest(), timeout=5)
    assert current.version == 0
    assert current.config.ssid == ""


def test_apply_then_get_configuration(stub):
    ack = stub.ApplyConfiguration(pb.ApplyConfigurationRequest(config=config(), version=3), timeout=5)
    assert ack.success is True
    assert ack.applied_version == 3
    assert ack.updated_at

    current = stub.GetConfiguration(pb.GetConfigurationRequest(), timeout=5)
    assert current.version == 3
    assert current.config.ssid == "Office"
    assert current.config.vlan_id == 20
    assert current.config.mac_address == "AA:BB:CC:DD:EE:FF"  # stored in upper case


@pytest.mark.parametrize("bad_config, bad_version", [
    (config(vlan_id=0), 1),
    (config(vlan_id=4095), 1),
    (config(ssid=""), 1),
    (config(ssid="x" * 33), 1),
    (config(mac="AA:BB:CC"), 1),
    (config(), 0),
])
def test_invalid_configuration_is_rejected_and_not_saved(stub, bad_config, bad_version):
    with pytest.raises(grpc.RpcError) as error:
        stub.ApplyConfiguration(pb.ApplyConfigurationRequest(config=bad_config, version=bad_version), timeout=5)
    assert error.value.code() == grpc.StatusCode.INVALID_ARGUMENT
    assert stub.GetConfiguration(pb.GetConfigurationRequest(), timeout=5).version == 0


def test_echo_returns_message_and_device_id(stub):
    reply = stub.Echo(pb.EchoRequest(message="ping"), timeout=5)
    assert reply.message == "ping"
    assert reply.device_id == "device-test"
    assert reply.received_at


def test_configuration_survives_restart(settings):
    store = DeviceStore(settings.db_path)
    store.save_identity("device-test", "access-point")
    store.apply_config(ssid="Lab", vlan_id=5, mac_address="AA:BB:CC:DD:EE:01", version=2)
    store.close()

    reopened = DeviceStore(settings.db_path)  # same file, as after a container restart
    assert reopened.get_config()["ssid"] == "Lab"
    assert reopened.get_config()["version"] == 2
    assert reopened.get_identity()["device_id"] == "device-test"
    reopened.close()


def test_device_id_is_required(monkeypatch):
    monkeypatch.delenv("DEVICE_ID", raising=False)
    with pytest.raises(RuntimeError, match="DEVICE_ID"):
        get_settings()
