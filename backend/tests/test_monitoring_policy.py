import pytest
from backend.app.services.snmp_service import validate_target

def test_monitoring_destination_must_be_private_and_allowlisted(monkeypatch):
    monkeypatch.setenv("MONITORING_ALLOWED_NETWORKS", "10.20.0.0/16")
    assert validate_target("10.20.1.5") == "10.20.1.5"
    with pytest.raises(ValueError):
        validate_target("10.21.1.5")
    with pytest.raises(ValueError):
        validate_target("8.8.8.8")

def test_monitoring_fails_closed_without_network_allowlist(monkeypatch):
    monkeypatch.setenv("MONITORING_ALLOWED_NETWORKS", "")
    with pytest.raises(ValueError):
        validate_target("10.20.1.5")
