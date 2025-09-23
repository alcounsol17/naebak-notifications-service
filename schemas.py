"""
مخططات التحقق من البيانات باستخدام Marshmallow
"""
from datetime import datetime

from marshmallow import Schema, ValidationError, fields, validate, validates


class NotificationSchema(Schema):
    """مخطط التحقق من الإشعار"""

    id = fields.Str(dump_only=True)
    title = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    message = fields.Str(required=True, validate=validate.Length(min=1, max=5000))

    type = fields.Str(
        validate=validate.OneOf(["info", "success", "warning", "error"]), missing="info"
    )
    priority = fields.Str(
        validate=validate.OneOf(["low", "normal", "high", "urgent"]), missing="normal"
    )
    category = fields.Str(validate=validate.Length(max=100), missing="general")

    target_user_id = fields.Str(validate=validate.Length(max=36), allow_none=True)
    target_role = fields.Str(validate=validate.Length(max=50), allow_none=True)
    target_group = fields.Str(validate=validate.Length(max=100), allow_none=True)

    action_url = fields.Url(allow_none=True)
    action_text = fields.Str(validate=validate.Length(max=100), allow_none=True)

    is_read = fields.Bool(dump_only=True)
    is_dismissed = fields.Bool(dump_only=True)
    is_archived = fields.Bool(dump_only=True)

    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    expires_at = fields.DateTime(allow_none=True)
    read_at = fields.DateTime(dump_only=True)
    dismissed_at = fields.DateTime(dump_only=True)

    source_service = fields.Str(validate=validate.Length(max=100), allow_none=True)
    correlation_id = fields.Str(validate=validate.Length(max=36), allow_none=True)
    metadata = fields.Dict(allow_none=True)

    delivery_channels = fields.List(
        fields.Str(validate=validate.OneOf(["web", "email", "sms", "push"])),
        missing=["web"],
    )
    delivery_status = fields.Dict(dump_only=True)
    delivery_attempts = fields.Int(dump_only=True)
    last_delivery_attempt = fields.DateTime(dump_only=True)

    @validates("expires_at")
    def validate_expires_at(self, value):
        """التحقق من تاريخ انتهاء الصلاحية"""
        if value and value <= datetime.utcnow():
            raise ValidationError("Expiration date must be in the future")


class NotificationUpdateSchema(Schema):
    """مخطط تحديث الإشعار"""

    is_read = fields.Bool()
    is_dismissed = fields.Bool()
    is_archived = fields.Bool()


class NotificationQuerySchema(Schema):
    """مخطط استعلام الإشعارات"""

    user_id = fields.Str(validate=validate.Length(max=36))
    category = fields.Str(validate=validate.Length(max=100))
    type = fields.Str(validate=validate.OneOf(["info", "success", "warning", "error"]))
    priority = fields.Str(validate=validate.OneOf(["low", "normal", "high", "urgent"]))
    unread_only = fields.Bool(missing=False)
    limit = fields.Int(validate=validate.Range(min=1, max=100), missing=50)
    offset = fields.Int(validate=validate.Range(min=0), missing=0)
    start_date = fields.DateTime()
    end_date = fields.DateTime()

    @validates("end_date")
    def validate_date_range(self, value):
        """التحقق من نطاق التواريخ"""
        start_date = self.context.get("start_date")
        if start_date and value and value <= start_date:
            raise ValidationError("End date must be after start date")


class NotificationTemplateSchema(Schema):
    """مخطط قالب الإشعار"""

    id = fields.Str(dump_only=True)
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    title_template = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    message_template = fields.Str(
        required=True, validate=validate.Length(min=1, max=5000)
    )

    default_type = fields.Str(
        validate=validate.OneOf(["info", "success", "warning", "error"]), missing="info"
    )
    default_priority = fields.Str(
        validate=validate.OneOf(["low", "normal", "high", "urgent"]), missing="normal"
    )
    default_category = fields.Str(validate=validate.Length(max=100), missing="general")
    default_channels = fields.List(
        fields.Str(validate=validate.OneOf(["web", "email", "sms", "push"])),
        missing=["web"],
    )

    description = fields.Str(validate=validate.Length(max=1000), allow_none=True)
    variables = fields.List(fields.Str(), missing=[])
    is_active = fields.Bool(missing=True)

    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    created_by = fields.Str(dump_only=True)


class NotificationTemplateRenderSchema(Schema):
    """مخطط تطبيق قالب الإشعار"""

    template_id = fields.Str(required=True)
    variables = fields.Dict(missing={})

    # Override template defaults if needed
    type = fields.Str(validate=validate.OneOf(["info", "success", "warning", "error"]))
    priority = fields.Str(validate=validate.OneOf(["low", "normal", "high", "urgent"]))
    category = fields.Str(validate=validate.Length(max=100))

    target_user_id = fields.Str(validate=validate.Length(max=36), allow_none=True)
    target_role = fields.Str(validate=validate.Length(max=50), allow_none=True)
    target_group = fields.Str(validate=validate.Length(max=100), allow_none=True)

    expires_at = fields.DateTime(allow_none=True)
    delivery_channels = fields.List(
        fields.Str(validate=validate.OneOf(["web", "email", "sms", "push"]))
    )


class NotificationStatsSchema(Schema):
    """مخطط إحصائيات الإشعارات"""

    id = fields.Str(dump_only=True)
    date = fields.Date(dump_only=True)

    total_sent = fields.Int(dump_only=True)
    total_read = fields.Int(dump_only=True)
    total_dismissed = fields.Int(dump_only=True)
    total_expired = fields.Int(dump_only=True)

    info_count = fields.Int(dump_only=True)
    success_count = fields.Int(dump_only=True)
    warning_count = fields.Int(dump_only=True)
    error_count = fields.Int(dump_only=True)

    low_priority_count = fields.Int(dump_only=True)
    normal_priority_count = fields.Int(dump_only=True)
    high_priority_count = fields.Int(dump_only=True)
    urgent_priority_count = fields.Int(dump_only=True)

    web_delivered = fields.Int(dump_only=True)
    email_delivered = fields.Int(dump_only=True)
    sms_delivered = fields.Int(dump_only=True)
    push_delivered = fields.Int(dump_only=True)

    avg_read_time_minutes = fields.Float(dump_only=True)
    avg_response_time_ms = fields.Float(dump_only=True)

    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class BulkNotificationSchema(Schema):
    """مخطط الإشعارات المجمعة"""

    notifications = fields.List(fields.Nested(NotificationSchema), required=True)

    @validates("notifications")
    def validate_notifications_count(self, value):
        """التحقق من عدد الإشعارات"""
        if len(value) > 100:
            raise ValidationError("Maximum 100 notifications per bulk request")
        if len(value) == 0:
            raise ValidationError("At least one notification is required")


class HealthCheckSchema(Schema):
    """مخطط فحص الصحة"""

    status = fields.Str(dump_only=True)
    service = fields.Str(dump_only=True)
    version = fields.Str(dump_only=True)
    timestamp = fields.DateTime(dump_only=True)

    database = fields.Dict(dump_only=True)
    redis = fields.Dict(dump_only=True)
    celery = fields.Dict(dump_only=True)

    uptime_seconds = fields.Float(dump_only=True)
    memory_usage_mb = fields.Float(dump_only=True)
    cpu_usage_percent = fields.Float(dump_only=True)


# Schema instances for reuse
notification_schema = NotificationSchema()
notifications_schema = NotificationSchema(many=True)
notification_update_schema = NotificationUpdateSchema()
notification_query_schema = NotificationQuerySchema()
notification_template_schema = NotificationTemplateSchema()
template_schema = NotificationTemplateSchema()  # Alias for compatibility
notification_templates_schema = NotificationTemplateSchema(many=True)
notification_template_render_schema = NotificationTemplateRenderSchema()
notification_stats_schema = NotificationStatsSchema()
notification_stats_list_schema = NotificationStatsSchema(many=True)
bulk_notification_schema = BulkNotificationSchema()
health_check_schema = HealthCheckSchema()
