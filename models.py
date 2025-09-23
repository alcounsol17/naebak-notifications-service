"""
نماذج قاعدة البيانات لخدمة الإشعارات
"""
import uuid
from datetime import datetime, timedelta

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index

db = SQLAlchemy()


class Notification(db.Model):
    """نموذج الإشعار"""

    __tablename__ = "notifications"

    # Primary fields
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = db.Column(db.String(255), nullable=False, index=True)
    message = db.Column(db.Text, nullable=False)

    # Classification fields
    type = db.Column(db.String(50), nullable=False, default="info", index=True)
    priority = db.Column(db.String(20), nullable=False, default="normal", index=True)
    category = db.Column(db.String(100), nullable=False, default="general", index=True)

    # Target fields
    target_user_id = db.Column(
        db.String(36), index=True
    )  # Specific user or None for broadcast
    target_role = db.Column(db.String(50), index=True)  # Role-based targeting
    target_group = db.Column(db.String(100), index=True)  # Group-based targeting

    # Action fields
    action_url = db.Column(db.String(500))
    action_text = db.Column(db.String(100))

    # Status fields
    is_read = db.Column(db.Boolean, default=False, nullable=False, index=True)
    is_dismissed = db.Column(db.Boolean, default=False, nullable=False, index=True)
    is_archived = db.Column(db.Boolean, default=False, nullable=False, index=True)

    # Timing fields
    created_at = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False, index=True
    )
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    expires_at = db.Column(db.DateTime, index=True)
    read_at = db.Column(db.DateTime)
    dismissed_at = db.Column(db.DateTime)

    # Metadata fields
    source_service = db.Column(
        db.String(100)
    )  # Which service created this notification
    correlation_id = db.Column(
        db.String(36), index=True
    )  # For tracking related notifications
    extra_data = db.Column(db.JSON)  # Additional data

    # Delivery tracking
    delivery_channels = db.Column(db.JSON)  # ['web', 'email', 'sms', 'push']
    delivery_status = db.Column(db.JSON)  # Status for each channel
    delivery_attempts = db.Column(db.Integer, default=0)
    last_delivery_attempt = db.Column(db.DateTime)

    # Indexes for performance
    __table_args__ = (
        Index("idx_user_created", "target_user_id", "created_at"),
        Index("idx_user_unread", "target_user_id", "is_read", "created_at"),
        Index("idx_priority_created", "priority", "created_at"),
        Index("idx_category_created", "category", "created_at"),
        Index("idx_expires_at", "expires_at"),
        Index("idx_correlation", "correlation_id"),
    )

    def __repr__(self):
        return f"<Notification {self.id}: {self.title}>"

    def to_dict(self):
        """تحويل الإشعار إلى قاموس"""
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "type": self.type,
            "priority": self.priority,
            "category": self.category,
            "target_user_id": self.target_user_id,
            "target_role": self.target_role,
            "target_group": self.target_group,
            "action_url": self.action_url,
            "action_text": self.action_text,
            "is_read": self.is_read,
            "is_dismissed": self.is_dismissed,
            "is_archived": self.is_archived,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "read_at": self.read_at.isoformat() if self.read_at else None,
            "dismissed_at": self.dismissed_at.isoformat()
            if self.dismissed_at
            else None,
            "source_service": self.source_service,
            "correlation_id": self.correlation_id,
            "extra_data": self.extra_data,
            "delivery_channels": self.delivery_channels,
            "delivery_status": self.delivery_status,
            "delivery_attempts": self.delivery_attempts,
            "last_delivery_attempt": self.last_delivery_attempt.isoformat()
            if self.last_delivery_attempt
            else None,
        }

    def mark_as_read(self):
        """تحديد الإشعار كمقروء"""
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()
            db.session.commit()

    def dismiss(self):
        """إخفاء الإشعار"""
        if not self.is_dismissed:
            self.is_dismissed = True
            self.dismissed_at = datetime.utcnow()
            db.session.commit()

    def archive(self):
        """أرشفة الإشعار"""
        if not self.is_archived:
            self.is_archived = True
            db.session.commit()

    def is_expired(self):
        """فحص انتهاء صلاحية الإشعار"""
        if self.expires_at:
            return datetime.utcnow() > self.expires_at
        return False

    @classmethod
    def get_user_notifications(cls, user_id, limit=50, offset=0, unread_only=False):
        """الحصول على إشعارات المستخدم"""
        query = cls.query.filter_by(target_user_id=user_id, is_archived=False)

        if unread_only:
            query = query.filter_by(is_read=False)

        return query.order_by(cls.created_at.desc()).offset(offset).limit(limit).all()

    @classmethod
    def get_broadcast_notifications(cls, limit=50, offset=0):
        """الحصول على الإشعارات العامة"""
        return (
            cls.query.filter_by(target_user_id=None, is_archived=False)
            .order_by(cls.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    @classmethod
    def get_by_category(cls, category, limit=50, offset=0):
        """الحصول على إشعارات حسب الفئة"""
        return (
            cls.query.filter_by(category=category, is_archived=False)
            .order_by(cls.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    @classmethod
    def get_high_priority(cls, limit=50, offset=0):
        """الحصول على الإشعارات عالية الأولوية"""
        return (
            cls.query.filter(
                cls.priority.in_(["high", "urgent"]), cls.is_archived == False
            )
            .order_by(cls.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    @classmethod
    def cleanup_expired(cls):
        """تنظيف الإشعارات المنتهية الصلاحية"""
        expired_notifications = cls.query.filter(
            cls.expires_at < datetime.utcnow()
        ).all()

        for notification in expired_notifications:
            notification.archive()

        return len(expired_notifications)


class NotificationTemplate(db.Model):
    """نموذج قوالب الإشعارات"""

    __tablename__ = "notification_templates"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(100), nullable=False, unique=True, index=True)
    title_template = db.Column(db.String(255), nullable=False)
    message_template = db.Column(db.Text, nullable=False)

    # Default values
    default_type = db.Column(db.String(50), default="info")
    default_priority = db.Column(db.String(20), default="normal")
    default_category = db.Column(db.String(100), default="general")
    default_channels = db.Column(db.JSON)  # Default delivery channels

    # Template metadata
    description = db.Column(db.Text)
    variables = db.Column(db.JSON)  # List of template variables
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Timing
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by = db.Column(db.String(36))  # User who created the template

    def __repr__(self):
        return f"<NotificationTemplate {self.name}>"

    def render(self, variables=None):
        """تطبيق المتغيرات على القالب"""
        if not variables:
            variables = {}

        try:
            title = self.title_template.format(**variables)
            message = self.message_template.format(**variables)
            return title, message
        except KeyError as e:
            raise ValueError(f"Missing template variable: {e}")

    def to_dict(self):
        """تحويل القالب إلى قاموس"""
        return {
            "id": self.id,
            "name": self.name,
            "title_template": self.title_template,
            "message_template": self.message_template,
            "default_type": self.default_type,
            "default_priority": self.default_priority,
            "default_category": self.default_category,
            "default_channels": self.default_channels,
            "description": self.description,
            "variables": self.variables,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "created_by": self.created_by,
        }


class NotificationStats(db.Model):
    """نموذج إحصائيات الإشعارات"""

    __tablename__ = "notification_stats"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    date = db.Column(db.Date, nullable=False, index=True)

    # Counts
    total_sent = db.Column(db.Integer, default=0)
    total_read = db.Column(db.Integer, default=0)
    total_dismissed = db.Column(db.Integer, default=0)
    total_expired = db.Column(db.Integer, default=0)

    # By type
    info_count = db.Column(db.Integer, default=0)
    success_count = db.Column(db.Integer, default=0)
    warning_count = db.Column(db.Integer, default=0)
    error_count = db.Column(db.Integer, default=0)

    # By priority
    low_priority_count = db.Column(db.Integer, default=0)
    normal_priority_count = db.Column(db.Integer, default=0)
    high_priority_count = db.Column(db.Integer, default=0)
    urgent_priority_count = db.Column(db.Integer, default=0)

    # Delivery stats
    web_delivered = db.Column(db.Integer, default=0)
    email_delivered = db.Column(db.Integer, default=0)
    sms_delivered = db.Column(db.Integer, default=0)
    push_delivered = db.Column(db.Integer, default=0)

    # Performance metrics
    avg_read_time_minutes = db.Column(db.Float)  # Average time to read
    avg_response_time_ms = db.Column(db.Float)  # Average API response time

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (Index("idx_date", "date"),)

    def __repr__(self):
        return f"<NotificationStats {self.date}>"

    def to_dict(self):
        """تحويل الإحصائيات إلى قاموس"""
        return {
            "id": self.id,
            "date": self.date.isoformat() if self.date else None,
            "total_sent": self.total_sent,
            "total_read": self.total_read,
            "total_dismissed": self.total_dismissed,
            "total_expired": self.total_expired,
            "info_count": self.info_count,
            "success_count": self.success_count,
            "warning_count": self.warning_count,
            "error_count": self.error_count,
            "low_priority_count": self.low_priority_count,
            "normal_priority_count": self.normal_priority_count,
            "high_priority_count": self.high_priority_count,
            "urgent_priority_count": self.urgent_priority_count,
            "web_delivered": self.web_delivered,
            "email_delivered": self.email_delivered,
            "sms_delivered": self.sms_delivered,
            "push_delivered": self.push_delivered,
            "avg_read_time_minutes": self.avg_read_time_minutes,
            "avg_response_time_ms": self.avg_response_time_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
