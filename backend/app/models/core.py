from datetime import datetime, timezone
from ..extensions import db

now = lambda: datetime.now(timezone.utc)

user_roles = db.Table(
    "user_roles",
    db.Column("user_id", db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    db.Column("role_id", db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)
user_permissions = db.Table("user_permissions", db.Column("user_id", db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True), db.Column("permission_id", db.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True))
role_permissions = db.Table(
    "role_permissions",
    db.Column("role_id", db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    db.Column("permission_id", db.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Timestamps:
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    updated_at = db.Column(db.DateTime, nullable=False, default=now, onupdate=now)


class Role(db.Model, Timestamps):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), unique=True, nullable=False)
    permissions = db.relationship("Permission", secondary=role_permissions, lazy="selectin")


class Permission(db.Model, Timestamps):
    __tablename__ = "permissions"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255))


class User(db.Model, Timestamps):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(160), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    deleted_at = db.Column(db.DateTime)
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime)
    totp_secret_encrypted = db.Column(db.Text)
    totp_enabled = db.Column(db.Boolean, nullable=False, default=False)
    last_login_at = db.Column(db.DateTime)
    roles = db.relationship("Role", secondary=user_roles, lazy="selectin")
    department = db.Column(db.String(120))
    slack_username = db.Column(db.String(80))
    permissions = db.relationship("Permission", secondary=user_permissions, lazy="selectin")
    printer_assignments = db.relationship("PrinterAssignment", foreign_keys="PrinterAssignment.user_id", back_populates="user", cascade="all, delete-orphan")


class Printer(db.Model, Timestamps):
    __tablename__ = "printers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    manufacturer = db.Column(db.String(80), nullable=False, default="HP")
    model = db.Column(db.String(120), nullable=False)
    serial_number = db.Column(db.String(120), unique=True)
    ip_address = db.Column(db.String(45), unique=True)
    mac_address = db.Column(db.String(17))
    hostname = db.Column(db.String(255))
    location = db.Column(db.String(180))
    department = db.Column(db.String(120))
    status = db.Column(
        db.Enum("online", "offline", "warning", "critical", "unknown", name="printer_status"),
        nullable=False,
        default="unknown",
    )
    firmware_version = db.Column(db.String(100))
    last_communication = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    deleted_at = db.Column(db.DateTime, index=True)
    cartridges = db.relationship("Cartridge", back_populates="printer")
    assignments = db.relationship("PrinterAssignment", back_populates="printer", cascade="all, delete-orphan")


class Cartridge(db.Model, Timestamps):
    __tablename__ = "cartridges"
    id = db.Column(db.Integer, primary_key=True)
    serial_number = db.Column(db.String(120), unique=True, nullable=False)
    manufacturer = db.Column(db.String(80), nullable=False, default="HP")
    model = db.Column(db.String(120), nullable=False)
    color = db.Column(
        db.Enum("black", "cyan", "magenta", "yellow", name="cartridge_color"),
        nullable=False,
    )
    status = db.Column(
        db.Enum(
            "installed", "available", "sent_for_refill", "returned_from_refill",
            "depleted", "retired", name="cartridge_status"
        ),
        nullable=False,
        default="available",
    )
    location = db.Column(db.String(180), nullable=False, default="Main warehouse")
    refill_count = db.Column(db.Integer, nullable=False, default=0)
    notes = db.Column(db.Text)
    printer_id = db.Column(db.Integer, db.ForeignKey("printers.id", ondelete="RESTRICT"))
    compatible_printer_models = db.Column(db.JSON)
    printer = db.relationship("Printer", back_populates="cartridges")
    __table_args__ = (
        db.CheckConstraint("refill_count >= 0 AND refill_count <= 8", name="ck_cartridge_refills_0_8"),
        db.Index("ix_cartridge_stock", "status", "model", "color"),
    )


class CartridgeHistory(db.Model):
    __tablename__ = "cartridge_history"
    id = db.Column(db.BigInteger, primary_key=True)
    cartridge_id = db.Column(db.Integer, db.ForeignKey("cartridges.id", ondelete="RESTRICT"), nullable=False, index=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    action = db.Column(db.String(50), nullable=False)
    from_status = db.Column(db.String(40))
    to_status = db.Column(db.String(40))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class Maintenance(db.Model, Timestamps):
    __tablename__ = "maintenance"
    id = db.Column(db.Integer, primary_key=True)
    printer_id = db.Column(db.Integer, db.ForeignKey("printers.id", ondelete="RESTRICT"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.Enum("open", "in_progress", "completed", "cancelled", name="maintenance_status"), nullable=False, default="open")
    performed_by = db.Column(db.String(160))
    completed_at = db.Column(db.DateTime)


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    action = db.Column(db.String(120), nullable=False)
    entity_type = db.Column(db.String(80), nullable=False)
    entity_id = db.Column(db.String(80))
    details = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=now, index=True)


class RecoveryCode(db.Model):
    __tablename__ = "recovery_codes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    code_hash = db.Column(db.String(255), nullable=False)
    used_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class PrinterAssignment(db.Model):
    __tablename__ = "printer_assignments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    printer_id = db.Column(db.Integer, db.ForeignKey("printers.id", ondelete="CASCADE"), nullable=False)
    assigned_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    user = db.relationship("User", foreign_keys=[user_id], back_populates="printer_assignments")
    printer = db.relationship("Printer", back_populates="assignments")
    __table_args__ = (db.UniqueConstraint("user_id", "printer_id", name="uq_printer_assignment"),)


class InvitationToken(db.Model):
    __tablename__ = "invitation_tokens"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    revoked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class PrinterMonitoringConfig(db.Model):
    __tablename__ = "printer_monitoring_configs"
    id = db.Column(db.Integer, primary_key=True)
    printer_id = db.Column(db.Integer, db.ForeignKey("printers.id", ondelete="CASCADE"), nullable=False, unique=True)
    protocol = db.Column(db.Enum("snmpv3", "snmpv2c", "ipp", name="monitoring_protocol"), nullable=False, default="snmpv3")
    port = db.Column(db.Integer, nullable=False, default=161)
    username = db.Column(db.String(120))
    auth_protocol = db.Column(db.String(30))
    auth_key_encrypted = db.Column(db.Text)
    privacy_protocol = db.Column(db.String(30))
    privacy_key_encrypted = db.Column(db.Text)
    community_encrypted = db.Column(db.Text)
    enabled = db.Column(db.Boolean, nullable=False, default=False)
    timeout_seconds = db.Column(db.Integer, nullable=False, default=3)
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    updated_at = db.Column(db.DateTime, nullable=False, default=now, onupdate=now)


class PrinterStatusHistory(db.Model):
    __tablename__ = "printer_status_history"
    id = db.Column(db.BigInteger, primary_key=True)
    printer_id = db.Column(db.Integer, db.ForeignKey("printers.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False)
    metrics = db.Column(db.JSON, nullable=False, default=dict)
    error_code = db.Column(db.String(120))
    error_description = db.Column(db.String(500))
    collected_at = db.Column(db.DateTime, nullable=False, default=now, index=True)


class PrinterCapability(db.Model):
    __tablename__ = "printer_capabilities"
    id = db.Column(db.Integer, primary_key=True)
    printer_id = db.Column(db.Integer, db.ForeignKey("printers.id", ondelete="CASCADE"), nullable=False)
    capability = db.Column(db.String(120), nullable=False)
    supported = db.Column(db.Boolean, nullable=False)
    details = db.Column(db.JSON)
    checked_at = db.Column(db.DateTime, nullable=False, default=now)
    __table_args__ = (db.UniqueConstraint("printer_id", "capability", name="uq_printer_capability"),)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.BigInteger, primary_key=True)
    recipient_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    dedupe_key = db.Column(db.String(190), nullable=False, unique=True)
    severity = db.Column(db.Enum("info","warning","critical",name="notification_severity"), nullable=False, default="info")
    title = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False)
    entity_type = db.Column(db.String(80))
    entity_id = db.Column(db.String(80))
    read_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=now, index=True)


class NotificationDelivery(db.Model):
    __tablename__ = "notification_deliveries"
    id = db.Column(db.BigInteger, primary_key=True)
    notification_id = db.Column(db.BigInteger, db.ForeignKey("notifications.id", ondelete="CASCADE"), nullable=False)
    channel = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.String(500))
    next_attempt_at = db.Column(db.DateTime, nullable=False, default=now)
    delivered_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    __table_args__ = (db.UniqueConstraint("notification_id","channel",name="uq_notification_delivery_channel"), db.Index("ix_notification_deliveries_due","status","next_attempt_at"))


class NotificationPreference(db.Model):
    __tablename__ = "notification_preferences"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    channel = db.Column(db.String(20), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    __table_args__ = (db.UniqueConstraint("user_id","channel",name="uq_notification_preference"),)


class WarehouseThreshold(db.Model):
    __tablename__ = "warehouse_thresholds"
    id = db.Column(db.Integer, primary_key=True)
    cartridge_model = db.Column(db.String(120), nullable=False)
    color = db.Column(db.String(20), nullable=False)
    minimum_stock = db.Column(db.Integer, nullable=False, default=0)
    compatible_printer_models = db.Column(db.JSON)
    refill_deadline_days = db.Column(db.Integer, nullable=False, default=14)
    updated_at = db.Column(db.DateTime, nullable=False, default=now, onupdate=now)
    __table_args__ = (db.UniqueConstraint("cartridge_model","color",name="uq_warehouse_threshold_model_color"),)


class WarehouseAlert(db.Model):
    __tablename__ = "warehouse_alerts"
    id = db.Column(db.Integer, primary_key=True)
    alert_key = db.Column(db.String(190), nullable=False, unique=True)
    cartridge_model = db.Column(db.String(120), nullable=False)
    color = db.Column(db.String(20), nullable=False)
    available_stock = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    resolved_at = db.Column(db.DateTime)


class SystemSetting(db.Model):
    __tablename__ = "system_settings"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(120), nullable=False, unique=True)
    value_json = db.Column(db.JSON, nullable=False)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    updated_at = db.Column(db.DateTime, nullable=False, default=now, onupdate=now)
