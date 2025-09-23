"""
اختبارات النماذج
"""
from datetime import datetime, timedelta

import pytest

from models import Notification, NotificationStats, NotificationTemplate, db


class TestNotification:
    """اختبارات نموذج الإشعار"""

    def test_create_notification(self, database, sample_notification_data):
        """اختبار إنشاء إشعار"""
        notification = Notification(**sample_notification_data)
        database.session.add(notification)
        database.session.commit()

        assert notification.id is not None
        assert notification.title == sample_notification_data["title"]
        assert notification.message == sample_notification_data["message"]
        assert notification.type == sample_notification_data["type"]
        assert notification.priority == sample_notification_data["priority"]
        assert notification.is_read is False
        assert notification.is_dismissed is False
        assert notification.is_archived is False
        assert notification.created_at is not None

    def test_notification_to_dict(self, sample_notification):
        """اختبار تحويل الإشعار إلى قاموس"""
        data = sample_notification.to_dict()

        assert isinstance(data, dict)
        assert data["id"] == sample_notification.id
        assert data["title"] == sample_notification.title
        assert data["message"] == sample_notification.message
        assert data["type"] == sample_notification.type
        assert data["priority"] == sample_notification.priority
        assert data["is_read"] == sample_notification.is_read
        assert "created_at" in data

    def test_mark_as_read(self, sample_notification):
        """اختبار تحديد الإشعار كمقروء"""
        assert sample_notification.is_read is False
        assert sample_notification.read_at is None

        sample_notification.mark_as_read()

        assert sample_notification.is_read is True
        assert sample_notification.read_at is not None

    def test_dismiss_notification(self, sample_notification):
        """اختبار إخفاء الإشعار"""
        assert sample_notification.is_dismissed is False
        assert sample_notification.dismissed_at is None

        sample_notification.dismiss()

        assert sample_notification.is_dismissed is True
        assert sample_notification.dismissed_at is not None

    def test_archive_notification(self, sample_notification):
        """اختبار أرشفة الإشعار"""
        assert sample_notification.is_archived is False

        sample_notification.archive()

        assert sample_notification.is_archived is True

    def test_is_expired(self, database):
        """اختبار فحص انتهاء الصلاحية"""
        # Notification without expiry
        notification1 = Notification(
            title="Test", message="Test message", type="info", priority="normal"
        )
        assert notification1.is_expired() is False

        # Future expiry
        notification2 = Notification(
            title="Test",
            message="Test message",
            type="info",
            priority="normal",
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
        assert notification2.is_expired() is False

        # Past expiry
        notification3 = Notification(
            title="Test",
            message="Test message",
            type="info",
            priority="normal",
            expires_at=datetime.utcnow() - timedelta(hours=1),
        )
        assert notification3.is_expired() is True

    def test_get_user_notifications(self, multiple_notifications):
        """اختبار الحصول على إشعارات المستخدم"""
        user1_notifications = Notification.get_user_notifications("user1")
        user2_notifications = Notification.get_user_notifications("user2")

        assert len(user1_notifications) == 2  # user1 has 2 notifications
        assert len(user2_notifications) == 1  # user2 has 1 notification

        # Test unread only
        unread_notifications = Notification.get_user_notifications(
            "user1", unread_only=True
        )
        assert len(unread_notifications) == 2  # All are unread by default

    def test_get_broadcast_notifications(self, multiple_notifications):
        """اختبار الحصول على الإشعارات العامة"""
        broadcast_notifications = Notification.get_broadcast_notifications()

        assert len(broadcast_notifications) == 1  # One broadcast notification
        assert broadcast_notifications[0].target_user_id is None

    def test_get_by_category(self, multiple_notifications):
        """اختبار الحصول على إشعارات حسب الفئة"""
        general_notifications = Notification.get_by_category("general")
        security_notifications = Notification.get_by_category("security")

        assert len(general_notifications) == 2  # Two general notifications
        assert len(security_notifications) == 1  # One security notification

    def test_get_high_priority(self, multiple_notifications):
        """اختبار الحصول على الإشعارات عالية الأولوية"""
        high_priority = Notification.get_high_priority()

        assert len(high_priority) == 2  # One high and one urgent
        priorities = [n.priority for n in high_priority]
        assert "high" in priorities
        assert "urgent" in priorities

    def test_cleanup_expired(self, database):
        """اختبار تنظيف الإشعارات المنتهية الصلاحية"""
        # Create expired notification
        expired_notification = Notification(
            title="Expired",
            message="Expired message",
            type="info",
            priority="normal",
            expires_at=datetime.utcnow() - timedelta(hours=1),
        )
        database.session.add(expired_notification)
        database.session.commit()

        # Create non-expired notification
        active_notification = Notification(
            title="Active",
            message="Active message",
            type="info",
            priority="normal",
            expires_at=datetime.utcnow() + timedelta(hours=1),
        )
        database.session.add(active_notification)
        database.session.commit()

        # Cleanup expired
        cleaned_count = Notification.cleanup_expired()

        assert cleaned_count == 1
        assert expired_notification.is_archived is True
        assert active_notification.is_archived is False


class TestNotificationTemplate:
    """اختبارات نموذج قالب الإشعار"""

    def test_create_template(self, database, sample_template_data):
        """اختبار إنشاء قالب"""
        template = NotificationTemplate(**sample_template_data)
        database.session.add(template)
        database.session.commit()

        assert template.id is not None
        assert template.name == sample_template_data["name"]
        assert template.title_template == sample_template_data["title_template"]
        assert template.message_template == sample_template_data["message_template"]
        assert template.is_active is True
        assert template.created_at is not None

    def test_template_to_dict(self, sample_template):
        """اختبار تحويل القالب إلى قاموس"""
        data = sample_template.to_dict()

        assert isinstance(data, dict)
        assert data["id"] == sample_template.id
        assert data["name"] == sample_template.name
        assert data["title_template"] == sample_template.title_template
        assert data["message_template"] == sample_template.message_template
        assert "created_at" in data

    def test_template_render(self, sample_template):
        """اختبار تطبيق المتغيرات على القالب"""
        variables = {"username": "John Doe", "platform": "Naebak"}

        title, message = sample_template.render(variables)

        assert title == "Welcome John Doe!"
        assert message == "Hello John Doe, welcome to Naebak!"

    def test_template_render_missing_variable(self, sample_template):
        """اختبار تطبيق القالب مع متغير مفقود"""
        variables = {
            "username": "John Doe"
            # Missing 'platform' variable
        }

        with pytest.raises(ValueError, match="Missing template variable"):
            sample_template.render(variables)

    def test_template_render_empty_variables(self, sample_template):
        """اختبار تطبيق القالب بدون متغيرات"""
        with pytest.raises(ValueError):
            sample_template.render({})


class TestNotificationStats:
    """اختبارات نموذج إحصائيات الإشعارات"""

    def test_create_stats(self, database):
        """اختبار إنشاء إحصائيات"""
        today = datetime.utcnow().date()

        stats = NotificationStats(
            date=today,
            total_sent=100,
            total_read=80,
            total_dismissed=10,
            info_count=50,
            success_count=30,
            warning_count=15,
            error_count=5,
        )

        database.session.add(stats)
        database.session.commit()

        assert stats.id is not None
        assert stats.date == today
        assert stats.total_sent == 100
        assert stats.total_read == 80
        assert stats.created_at is not None

    def test_stats_to_dict(self, database):
        """اختبار تحويل الإحصائيات إلى قاموس"""
        today = datetime.utcnow().date()

        stats = NotificationStats(
            date=today, total_sent=50, total_read=40, info_count=25, success_count=25
        )

        database.session.add(stats)
        database.session.commit()

        data = stats.to_dict()

        assert isinstance(data, dict)
        assert data["total_sent"] == 50
        assert data["total_read"] == 40
        assert data["info_count"] == 25
        assert data["success_count"] == 25
        assert "date" in data
        assert "created_at" in data


class TestDatabaseRelationships:
    """اختبارات العلاقات في قاعدة البيانات"""

    def test_notification_indexes(self, database):
        """اختبار فهارس الإشعارات"""
        # This test ensures that the database indexes are created properly
        # We can test this by creating notifications and checking query performance

        # Create multiple notifications for different users
        for i in range(100):
            notification = Notification(
                title=f"Test {i}",
                message=f"Test message {i}",
                type="info",
                priority="normal",
                target_user_id=f"user{i % 10}",  # 10 different users
                category=f"category{i % 5}",  # 5 different categories
            )
            database.session.add(notification)

        database.session.commit()

        # Test that queries work efficiently (no specific performance test here,
        # but ensures the indexes don't cause errors)
        user_notifications = Notification.query.filter_by(target_user_id="user1").all()
        category_notifications = Notification.query.filter_by(
            category="category1"
        ).all()

        assert len(user_notifications) == 10  # user1 appears 10 times
        assert len(category_notifications) == 20  # category1 appears 20 times

    def test_notification_constraints(self, database):
        """اختبار قيود قاعدة البيانات"""
        # Test that required fields are enforced
        with pytest.raises(Exception):  # Should raise IntegrityError
            notification = Notification(
                # Missing required title
                message="Test message",
                type="info",
                priority="normal",
            )
            database.session.add(notification)
            database.session.commit()

    def test_template_unique_name(self, database):
        """اختبار تفرد اسم القالب"""
        template1 = NotificationTemplate(
            name="unique_template",
            title_template="Title 1",
            message_template="Message 1",
        )
        database.session.add(template1)
        database.session.commit()

        # Try to create another template with the same name
        template2 = NotificationTemplate(
            name="unique_template",  # Same name
            title_template="Title 2",
            message_template="Message 2",
        )
        database.session.add(template2)

        with pytest.raises(Exception):  # Should raise IntegrityError
            database.session.commit()
