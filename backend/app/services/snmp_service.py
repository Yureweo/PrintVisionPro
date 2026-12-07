"""SNMP printer telemetry with strict destination allow-listing and encrypted secrets."""
import asyncio
import ipaddress
import os
from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
from pysnmp.hlapi.v3arch.asyncio import (
    SnmpEngine, UsmUserData, CommunityData, UdpTransportTarget, ContextData,
    ObjectType, ObjectIdentity, get_cmd,
    usmHMACSHAAuthProtocol, usmHMAC192SHA256AuthProtocol,
    usmAesCfb128Protocol, usmDESPrivProtocol,
)

SYS_DESCR="1.3.6.1.2.1.1.1.0"
SYS_UPTIME="1.3.6.1.2.1.1.3.0"
HR_PRINTER_STATUS="1.3.6.1.2.1.25.3.5.1.1.1"
PRT_SUPPLY_LEVEL="1.3.6.1.2.1.43.11.1.1.9.1.1"
PRT_SUPPLY_MAX="1.3.6.1.2.1.43.11.1.1.10.1.1"
PRT_SUPPLY_DESC="1.3.6.1.2.1.43.11.1.1.6.1.1"
STATUS={1:"other",2:"unknown",3:"idle",4:"printing",5:"warmup"}

def decrypt(value):
    if not value:return None
    key=current_app.config.get("TOTP_ENCRYPTION_KEY")
    return Fernet(key.encode() if isinstance(key,str) else key).decrypt(value.encode()).decode()

def validate_target(address):
    ip=ipaddress.ip_address(address)
    if not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        raise ValueError("Printer address is not an allowed private unicast address")
    ranges=[x.strip() for x in os.getenv("MONITORING_ALLOWED_NETWORKS","").split(",") if x.strip()]
    if not ranges or not any(ip in ipaddress.ip_network(cidr,strict=False) for cidr in ranges):
        raise ValueError("Printer address is outside administrator-approved monitoring networks")
    return str(ip)

async def _get(config, printer):
    address=validate_target(printer.ip_address)
    if config.protocol=="snmpv2c":
        if os.getenv("ALLOW_SNMP_V2C","false").lower()!="true":
            raise ValueError("SNMPv2c is disabled by server policy")
        community=decrypt(config.community_encrypted)
        if not community:raise ValueError("SNMPv2c community is not configured")
        auth=CommunityData(community,mpModel=1)
    elif config.protocol=="snmpv3":
        if not config.username or not config.auth_key_encrypted:raise ValueError("SNMPv3 credentials are incomplete")
        auth_protocol={"SHA":usmHMACSHAAuthProtocol,"SHA256":usmHMAC192SHA256AuthProtocol}.get(config.auth_protocol or "SHA")
        if not auth_protocol:raise ValueError("Unsupported SNMPv3 authentication protocol")
        privacy_protocol={"AES":usmAesCfb128Protocol,"DES":usmDESPrivProtocol}.get(config.privacy_protocol or "AES")
        auth_key=decrypt(config.auth_key_encrypted)
        privacy_key=decrypt(config.privacy_key_encrypted) if config.privacy_key_encrypted else None
        auth=UsmUserData(config.username,auth_key,privacy_key,authProtocol=auth_protocol,
                         privProtocol=privacy_protocol if privacy_key else None)
    else:
        raise ValueError("IPP polling is not configured in this worker build")
    target=await UdpTransportTarget.create((address,config.port),timeout=min(max(config.timeout_seconds,1),10),retries=1)
    engine=SnmpEngine()
    oids=[SYS_DESCR,SYS_UPTIME,HR_PRINTER_STATUS,PRT_SUPPLY_LEVEL,PRT_SUPPLY_MAX,PRT_SUPPLY_DESC]
    error_indication,error_status,error_index,var_binds=await get_cmd(
        engine,auth,target,ContextData(),*[ObjectType(ObjectIdentity(oid)) for oid in oids]
    )
    if error_indication:raise TimeoutError("SNMP device did not respond")
    if error_status:raise RuntimeError("SNMP agent rejected telemetry request")
    values={str(name):value for name,value in var_binds}
    description=str(values.get(SYS_DESCR,"")) if SYS_DESCR in values else None
    uptime=str(values.get(SYS_UPTIME,"")) if SYS_UPTIME in values else None
    raw_status=int(values[HR_PRINTER_STATUS]) if HR_PRINTER_STATUS in values and str(values[HR_PRINTER_STATUS]).isdigit() else None
    level=values.get(PRT_SUPPLY_LEVEL);maximum=values.get(PRT_SUPPLY_MAX);supply=values.get(PRT_SUPPLY_DESC)
    metrics={
      "availability":"available","sys_description":description or None,"uptime_ticks":uptime,
      "device_status":STATUS.get(raw_status,"unknown") if raw_status is not None else None,
      "consumables":[{"description":str(supply),"level":int(level),"max_capacity":int(maximum)}
        ] if level is not None and maximum is not None and str(level).lstrip("-").isdigit() and str(maximum).isdigit() and int(maximum)>0 else None,
    }
    return metrics

def collect(config,printer):
    return asyncio.run(_get(config,printer))
