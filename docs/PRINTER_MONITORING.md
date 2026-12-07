# Printer monitoring setup

## Scope and safety

The monitoring worker polls only printers already registered in PRINTMANAGER. It does not scan networks or discover arbitrary hosts. The destination IP must be a private unicast address contained in `MONITORING_ALLOWED_NETWORKS`. An empty allow-list disables polling. Never place a public IP or a general Internet route in the allow-list.

Set the following in the backend environment:

```dotenv
MONITORING_ALLOWED_NETWORKS=10.20.0.0/16,192.168.50.0/24
ALLOW_SNMP_V2C=false
MONITORING_INTERVAL_SECONDS=180
```

SNMPv3 is preferred and is the default. Authentication and privacy keys are encrypted with the existing `TOTP_ENCRYPTION_KEY` Fernet key. SNMPv2c is refused unless the administrator explicitly enables it with `ALLOW_SNMP_V2C=true`. Do not reuse production credentials in test environments.

## Configure a printer

1. Register the printer with its fixed IP address.
2. Ensure the address is inside an approved CIDR.
3. As an administrator, send `PUT /api/v1/printers/{id}/monitoring` with JSON:
   
```json
{
  "protocol": "snmpv3",
  "port": 161,
  "username": "monitor-readonly",
  "auth_protocol": "SHA",
  "auth_key": "supply-through-secure-admin-session",
  "privacy_protocol": "AES",
  "privacy_key": "supply-through-secure-admin-session",
  "timeout_seconds": 3,
  "enabled": true
}
```

The API never returns secrets. If rotating a key, provide the new key; omitting a key retains the existing encrypted value. Use a read-only SNMP account. Do not grant SNMP SET rights to the monitoring account.

## Run the worker

From repository root after activating `.venv`:

```powershell
$env:PYTHONPATH = "backend"
python -m app.worker
```

Linux/macOS:

```bash
PYTHONPATH=backend python -m app.worker
```

Run the worker as a separate supervised process/service, not inside Flask's development reloader. A MySQL advisory lock prevents a second copy from polling concurrently.

## Current telemetry limits

Current SNMP GET collection reads system description, uptime, host-resource printer status, and one best-effort Printer-MIB supply-table instance. Printer-MIB supplies are vendor/device-dependent. Unsupported readings are null, not zero. This is not yet a complete supply-table walk, color-to-toner mapping, HP-specific MIB integration, IPP implementation, or remote configuration service. The HP Color LaserJet Enterprise MFP M480 must be validated against its actual firmware and enabled MIB set before interpreting toner or tray values.

## Troubleshooting

- No polling occurs: check the worker process, approved CIDR list, printer active state, and enabled monitoring config.
- Destination rejected: confirm the registered IP belongs to a private unicast CIDR in `MONITORING_ALLOWED_NETWORKS`.
- SNMPv2c refused: leave it disabled where possible; otherwise obtain explicit security approval and set `ALLOW_SNMP_V2C=true`.
- Timeout: verify routing, UDP port 161, ACLs, SNMP agent status and credentials. Do not expose secrets in logs or support tickets.
- Missing supply metric: the printer may not implement that Printer-MIB table instance; missing is not equivalent to empty.

