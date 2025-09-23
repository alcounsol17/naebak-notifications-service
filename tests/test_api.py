"""
اختبارات API
"""
import json
from datetime import datetime, timedelta

import pytest

from models import Notification, NotificationTemplate, db


class TestNotificationAPI:
    """اختبارات API الإشعارات"""

    def test_create_notification_success(self, client, sample_notification_data):
        """اختبار إنشاء إشعار بنجاح"""
        response = client.post(
            "/api/v1/notifications",
            data=json.dumps(sample_notification_data),
            content_type="application/json",
        )

        assert response.status_code == 201
        data = json.loads(response.data)

        assert data["success"] is True
        assert "notification" in data
        assert data["notification"]["title"] == sample_notification_data["title"]
        assert data["notification"]["message"] == sample_notification_data["message"]
        assert data["notification"]["type"] == sample_notification_data["type"]
        assert "timestamp" in data

    def test_create_notification_missing_title(self, client):
        """اختبار إنشاء إشعار بدون عنوان"""
        data = {"message": "Test message", "type": "info"}

        response = client.post(
            "/api/v1/notifications",
            data=json.dumps(data),
            content_type="application/json",
        )

        assert response.status_code == 400
        response_data = json.loads(response.data)
        assert "error" in response_data

    def test_create_notification_missing_message(self, client):
        """اختبار إنشاء إشعار بدون رسالة"""
        data = {"title": "Test Title", "type": "info"}

        response = client.post(
            "/api/v1/notifications",
            data=json.dumps(data),
            content_type="application/json",
        )

        assert response.status_code == 400
        response_data = json.loads(response.data)
        assert "error" in response_data

    def test_create_notification_invalid_type(self, client):
        """اختبار إنشاء إشعار بنوع غير صحيح"""
        data = {
            "title": "Test Title",
            "message": "Test message",
            "type": "invalid_type",
        }

        response = client.post(
            "/api/v1/notifications",
            data=json.dumps(data),
            content_type="application/json",
        )

        assert response.status_code == 400
        response_data = json.loads(response.data)
        assert "error" in response_data

    def test_create_notification_invalid_priority(self, client):
        """اختبار إنشاء إشعار بأولوية غير صحيحة"""
        data = {
            "title": "Test Title",
            "message": "Test message",
            "type": "info",
            "priority": "invalid_priority",
        }

        response = client.post(
            "/api/v1/notifications",
            data=json.dumps(data),
            content_type="application/json",
        )

        assert response.status_code == 400
        response_data = json.loads(response.data)
        assert "error" in response_data

    def test_list_notifications_empty(self, client):
        """اختبار قائمة الإشعارات الفارغة"""
        response = client.get("/api/v1/notifications")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "notifications" in data
        assert len(data["notifications"]) == 0
        assert data["total"] == 0
        assert data["count"] == 0

    def test_list_notifications_with_data(self, client, multiple_notifications):
        """اختبار قائمة الإشعارات مع البيانات"""
        response = client.get("/api/v1/notifications")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "notifications" in data
        assert len(data["notifications"]) == 4  # We have 4 test notifications
        assert data["total"] == 4
        assert data["count"] == 4

    def test_list_notifications_filter_by_user(self, client, multiple_notifications):
        """اختبار فلترة الإشعارات حسب المستخدم"""
        response = client.get("/api/v1/notifications?user_id=user1")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 2  # user1 has 2 notifications
        for notification in data["notifications"]:
            assert notification["target_user_id"] == "user1"

    def test_list_notifications_filter_by_category(
        self, client, multiple_notifications
    ):
        """اختبار فلترة الإشعارات حسب الفئة"""
        response = client.get("/api/v1/notifications?category=general")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 2  # 2 general notifications
        for notification in data["notifications"]:
            assert notification["category"] == "general"

    def test_list_notifications_filter_by_type(self, client, multiple_notifications):
        """اختبار فلترة الإشعارات حسب النوع"""
        response = client.get("/api/v1/notifications?type=warning")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 1  # 1 warning notification
        assert data["notifications"][0]["type"] == "warning"

    def test_list_notifications_filter_by_priority(
        self, client, multiple_notifications
    ):
        """اختبار فلترة الإشعارات حسب الأولوية"""
        response = client.get("/api/v1/notifications?priority=urgent")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 1  # 1 urgent notification
        assert data["notifications"][0]["priority"] == "urgent"

    def test_list_notifications_unread_only(self, client, multiple_notifications):
        """اختبار فلترة الإشعارات غير المقروءة فقط"""
        # Mark one notification as read
        notification = multiple_notifications[0]
        notification.mark_as_read()

        response = client.get("/api/v1/notifications?unread_only=true")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 3  # 3 unread notifications
        for notification in data["notifications"]:
            assert notification["is_read"] is False

    def test_list_notifications_pagination(self, client, multiple_notifications):
        """اختبار تقسيم الصفحات"""
        response = client.get("/api/v1/notifications?limit=2&offset=0")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 2
        assert data["total"] == 4
        assert data["count"] == 2

        # Test second page
        response = client.get("/api/v1/notifications?limit=2&offset=2")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert len(data["notifications"]) == 2
        assert data["total"] == 4
        assert data["count"] == 2

    def test_get_notification_success(self, client, sample_notification):
        """اختبار الحصول على إشعار محدد"""
        response = client.get(f"/api/v1/notifications/{sample_notification.id}")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "notification" in data
        assert data["notification"]["id"] == sample_notification.id
        assert data["notification"]["title"] == sample_notification.title
        assert "source" in data  # Should indicate database or cache

    def test_get_notification_not_found(self, client):
        """اختبار الحصول على إشعار غير موجود"""
        response = client.get("/api/v1/notifications/nonexistent-id")

        assert response.status_code == 404
        data = json.loads(response.data)
        assert "error" in data

    def test_update_notification_mark_as_read(self, client, sample_notification):
        """اختبار تحديث الإشعار كمقروء"""
        update_data = {"is_read": True}

        response = client.put(
            f"/api/v1/notifications/{sample_notification.id}",
            data=json.dumps(update_data),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["success"] is True
        assert data["notification"]["is_read"] is True
        assert data["notification"]["read_at"] is not None

    def test_update_notification_dismiss(self, client, sample_notification):
        """اختبار إخفاء الإشعار"""
        update_data = {"is_dismissed": True}

        response = client.put(
            f"/api/v1/notifications/{sample_notification.id}",
            data=json.dumps(update_data),
            content_type="application/json",
        )

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["success"] is True
        assert data["notification"]["is_dismissed"] is True
        assert data["notification"]["dismissed_at"] is not None

    def test_update_notification_not_found(self, client):
        """اختبار تحديث إشعار غير موجود"""
        update_data = {"is_read": True}

        response = client.put(
            "/api/v1/notifications/nonexistent-id",
            data=json.dumps(update_data),
            content_type="application/json",
        )

        assert response.status_code == 404
        data = json.loads(response.data)
        assert "error" in data


class TestStatsAPI:
    """اختبارات API الإحصائيات"""

    def test_get_stats_empty(self, client):
        """اختبار الإحصائيات الفارغة"""
        response = client.get("/api/v1/notifications/stats")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "stats" in data
        assert data["stats"]["total"] == 0
        assert data["stats"]["read"] == 0
        assert data["stats"]["dismissed"] == 0
        assert data["stats"]["unread"] == 0
        assert data["stats"]["read_rate"] == 0

    def test_get_stats_with_data(self, client, multiple_notifications):
        """اختبار الإحصائيات مع البيانات"""
        # Mark some notifications as read
        multiple_notifications[0].mark_as_read()
        multiple_notifications[1].dismiss()

        response = client.get("/api/v1/notifications/stats")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["stats"]["total"] == 4
        assert data["stats"]["read"] == 1
        assert data["stats"]["dismissed"] == 1
        assert data["stats"]["unread"] == 3
        assert data["stats"]["read_rate"] == 25.0  # 1/4 * 100

    def test_get_stats_by_user(self, client, multiple_notifications):
        """اختبار الإحصائيات حسب المستخدم"""
        response = client.get("/api/v1/notifications/stats?user_id=user1")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["stats"]["total"] == 2  # user1 has 2 notifications
        assert data["user_id"] == "user1"

    def test_get_stats_by_type(self, client, multiple_notifications):
        """اختبار الإحصائيات حسب النوع"""
        response = client.get("/api/v1/notifications/stats")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "by_type" in data["stats"]
        assert data["stats"]["by_type"]["info"] == 1
        assert data["stats"]["by_type"]["warning"] == 1
        assert data["stats"]["by_type"]["error"] == 1
        assert data["stats"]["by_type"]["success"] == 1

    def test_get_stats_by_priority(self, client, multiple_notifications):
        """اختبار الإحصائيات حسب الأولوية"""
        response = client.get("/api/v1/notifications/stats")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert "by_priority" in data["stats"]
        assert data["stats"]["by_priority"]["normal"] == 1
        assert data["stats"]["by_priority"]["high"] == 1
        assert data["stats"]["by_priority"]["urgent"] == 1
        assert data["stats"]["by_priority"]["low"] == 1

    def test_get_stats_custom_period(self, client, multiple_notifications):
        """اختبار الإحصائيات لفترة مخصصة"""
        response = client.get("/api/v1/notifications/stats?days=1")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["period_days"] == 1
        assert "stats" in data


class TestHealthAPI:
    """اختبارات API فحص الصحة"""

    def test_health_check(self, client):
        """اختبار فحص الصحة الأساسي"""
        response = client.get("/health")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["status"] in ["healthy", "degraded", "unhealthy"]
        assert data["service"] == "naebak-notifications-service"
        assert "timestamp" in data
        assert "database" in data
        assert "system" in data

    def test_detailed_health_check(self, client):
        """اختبار فحص الصحة المفصل"""
        response = client.get("/monitoring/health")

        assert response.status_code in [200, 503]  # Healthy or unhealthy
        data = json.loads(response.data)

        assert data["service"] == "naebak-notifications-service"
        assert data["version"] == "2.0.0"
        assert "database" in data
        assert "system" in data

    def test_service_stats(self, client):
        """اختبار إحصائيات الخدمة"""
        response = client.get("/monitoring/stats")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["service"] == "naebak-notifications-service"
        assert data["version"] == "2.0.0"
        assert "uptime_seconds" in data
        assert "system" in data

    def test_metrics_endpoint(self, client):
        """اختبار نقطة نهاية المقاييس"""
        response = client.get("/metrics")

        assert response.status_code == 200
        assert response.content_type == "text/plain; version=0.0.4; charset=utf-8"

        # Check that response contains Prometheus metrics
        data = response.data.decode("utf-8")
        assert "notifications_total" in data or "api_requests_total" in data


class TestServiceInfo:
    """اختبارات معلومات الخدمة"""

    def test_service_index(self, client):
        """اختبار صفحة معلومات الخدمة"""
        response = client.get("/")

        assert response.status_code == 200
        data = json.loads(response.data)

        assert data["service"] == "Naebak Notifications Service"
        assert data["version"] == "2.0.0"
        assert "description" in data
        assert "features" in data
        assert "endpoints" in data
        assert "database_status" in data
        assert "redis_status" in data


class TestErrorHandling:
    """اختبارات معالجة الأخطاء"""

    def test_invalid_json(self, client):
        """اختبار JSON غير صحيح"""
        response = client.post(
            "/api/v1/notifications",
            data="invalid json",
            content_type="application/json",
        )

        assert response.status_code == 400
        data = json.loads(response.data)
        assert "error" in data

    def test_missing_content_type(self, client):
        """اختبار نوع المحتوى المفقود"""
        response = client.post(
            "/api/v1/notifications",
            data=json.dumps({"title": "Test", "message": "Test"})
            # Missing content_type
        )

        # Should still work but might log a warning
        assert response.status_code in [
            400,
            415,
        ]  # Bad Request or Unsupported Media Type

    def test_large_payload(self, client):
        """اختبار حمولة كبيرة"""
        large_message = "x" * 10000  # 10KB message

        data = {"title": "Test", "message": large_message, "type": "info"}

        response = client.post(
            "/api/v1/notifications",
            data=json.dumps(data),
            content_type="application/json",
        )

        # Should be rejected due to message length validation
        assert response.status_code == 400
        response_data = json.loads(response.data)
        assert "error" in response_data
