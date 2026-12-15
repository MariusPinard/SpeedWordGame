import argparse
import signal
from types import SimpleNamespace

import pytest

from speedwordgame.runtime import network_device, network_options, stop_request


def test_device_choice_and_cli_override(monkeypatch, capsys):
    monkeypatch.delenv("IGS_DEVICE", raising=False)
    monkeypatch.delenv("IGS_PORT", raising=False)
    parser = argparse.ArgumentParser()
    network_options(parser)
    devices = ["Ethernet local"]
    igs = SimpleNamespace(net_devices_list=lambda: devices)

    assert network_device(igs, parser, parser.parse_args([])) == "Ethernet local"
    devices.append("Réseau virtuel")
    with pytest.raises(SystemExit) as failure:
        network_device(igs, parser, parser.parse_args([]))
    assert failure.value.code == 2
    assert "Ethernet local\n  Réseau virtuel" in capsys.readouterr().err

    assert network_device(igs, parser, parser.parse_args(["--list-devices"])) is None
    assert capsys.readouterr().out.splitlines() == devices
    monkeypatch.setenv("IGS_DEVICE", "Réseau virtuel")
    parser = argparse.ArgumentParser()
    network_options(parser)
    assert network_device(igs, parser, parser.parse_args([])) == "Réseau virtuel"
    options = parser.parse_args(["--device", "Ethernet local"])
    assert network_device(igs, parser, options) == "Ethernet local"


def test_stop_request_from_file_or_signal(tmp_path):
    stop_file = tmp_path / "stop"
    with stop_request(stop_file) as should_stop:
        assert not should_stop()
        stop_file.touch()
        assert should_stop()

    previous = signal.getsignal(signal.SIGTERM)
    with stop_request(None) as should_stop:
        assert not should_stop()
        signal.raise_signal(signal.SIGTERM)
        assert should_stop()
    assert signal.getsignal(signal.SIGTERM) == previous
