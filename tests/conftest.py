"""
إعدادات الاختبارات
"""
import os
import tempfile
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

import pytest
import redis
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

from app import create_app

# Import application components
from config import TestingConfig
from models import Notification, NotificationStats, NotificationTemplate, db


@pytest.fixture(scope="session")
def app():
    """إنشاء تطبيق للاختبارات"""
    app = create_app("testing")

    # Override config for testing
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    app.config["REDIS_URL"] = "redis://localhost:6379/15"  # Test database
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False

    with app.app_context():
        yield app


@pytest.fixture(scope="session")
def database(app):
    """إعداد قاعدة البيانات للاختبارات"""
    db.create_all()
    yield db
    db.drop_all()


@pytest.fixture
def client(app):
    """عميل الاختبار"""
    return app.test_client()


@pytest.fixture
def runner(app):
    """مشغل أوامر الاختبار"""
    return app.test_cli_runner()


@pytest.fixture
def redis_client():
    """عميل Redis للاختبارات"""
    try:
        client = redis.Redis(host="localhost", port=6379, db=15, decode_responses=True)
        client.ping()
        yield client
        # Clean up test data
        client.flushdb()
    except redis.ConnectionError:
        # Mock Redis if not available
        yield Mock()


@pytest.fixture(autouse=True)
def clean_database(database):
    """تنظيف قاعدة البيانات بين الاختبارات"""
    yield
    # Clean up after each test
    database.session.rollback()
    for table in reversed(database.metadata.sorted_tables):
        database.session.execute(table.delete())
    database.session.commit()


@pytest.fixture
def sample_notification_data():
    """بيانات إشعار نموذجية"""
    return {
        "title": "Test Notification",
        "message": "This is a test notification message",
        "type": "info",
        "priority": "normal",
        "category": "test",
        "target_user_id": "user123",
        "delivery_channels": ["web", "email"],
    }


@pytest.fixture
def sample_notification(database, sample_notification_data):
    """إشعار نموذجي في قاعدة البيانات"""
    notification = Notification(**sample_notification_data)
    database.session.add(notification)
    database.session.commit()
    return notification


@pytest.fixture
def multiple_notifications(database):
    """عدة إشعارات للاختبار"""
    notifications = []

    # Create notifications with different properties
    test_data = [
        {
            "title": "Info Notification",
            "message": "Info message",
            "type": "info",
            "priority": "normal",
            "category": "general",
            "target_user_id": "user1",
        },
        {
            "title": "Warning Notification",
            "message": "Warning message",
            "type": "warning",
            "priority": "high",
            "category": "security",
            "target_user_id": "user1",
        },
        {
            "title": "Error Notification",
            "message": "Error message",
            "type": "error",
            "priority": "urgent",
            "category": "system",
            "target_user_id": "user2",
        },
        {
            "title": "Success Notification",
            "message": "Success message",
            "type": "success",
            "priority": "low",
            "category": "general",
            "target_user_id": None,  # Broadcast
        },
    ]

    for data in test_data:
        notification = Notification(**data)
        database.session.add(notification)
        notifications.append(notification)

    database.session.commit()
    return notifications


@pytest.fixture
def sample_template_data():
    """بيانات قالب نموذجية"""
    return {
        "name": "welcome_template",
        "title_template": "Welcome {username}!",
        "message_template": "Hello {username}, welcome to {platform}!",
        "default_type": "info",
        "default_priority": "normal",
        "default_category": "welcome",
        "variables": ["username", "platform"],
        "description": "Welcome message template",
    }


@pytest.fixture
def sample_template(database, sample_template_data):
    """قالب نموذجي في قاعدة البيانات"""
    template = NotificationTemplate(**sample_template_data)
    database.session.add(template)
    database.session.commit()
    return template


@pytest.fixture
def auth_headers():
    """رؤوس المصادقة للاختبارات"""
    return {"Authorization": "Bearer test-token", "Content-Type": "application/json"}


@pytest.fixture
def mock_redis():
    """Redis وهمي للاختبارات"""
    with patch("redis.Redis") as mock:
        mock_instance = Mock()
        mock_instance.ping.return_value = True
        mock_instance.get.return_value = None
        mock_instance.set.return_value = True
        mock_instance.setex.return_value = True
        mock_instance.delete.return_value = 1
        mock_instance.flushdb.return_value = True
        mock.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_metrics():
    """مقاييس وهمية للاختبارات"""
    with patch("monitoring.metrics_collector") as mock:
        mock_instance = Mock()
        mock_instance.record_notification_created = Mock()
        mock_instance.record_notification_read = Mock()
        mock_instance.record_notification_dismissed = Mock()
        mock_instance.time_notification_processing = Mock()
        mock.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def expired_notification(database):
    """إشعار منتهي الصلاحية"""
    notification = Notification(
        title="Expired Notification",
        message="This notification has expired",
        type="info",
        priority="normal",
        category="test",
        expires_at=datetime.utcnow() - timedelta(hours=1),  # Expired 1 hour ago
    )
    database.session.add(notification)
    database.session.commit()
    return notification


@pytest.fixture
def read_notification(database):
    """إشعار مقروء"""
    notification = Notification(
        title="Read Notification",
        message="This notification has been read",
        type="info",
        priority="normal",
        category="test",
        is_read=True,
        read_at=datetime.utcnow(),
    )
    database.session.add(notification)
    database.session.commit()
    return notification


@pytest.fixture
def dismissed_notification(database):
    """إشعار مخفي"""
    notification = Notification(
        title="Dismissed Notification",
        message="This notification has been dismissed",
        type="info",
        priority="normal",
        category="test",
        is_dismissed=True,
        dismissed_at=datetime.utcnow(),
    )
    database.session.add(notification)
    database.session.commit()
    return notification


# Helper functions for tests
def create_test_notification(**kwargs):
    """إنشاء إشعار للاختبار"""
    default_data = {
        "title": "Test Notification",
        "message": "Test message",
        "type": "info",
        "priority": "normal",
        "category": "test",
    }
    default_data.update(kwargs)
    return Notification(**default_data)


def create_test_template(**kwargs):
    """إنشاء قالب للاختبار"""
    default_data = {
        "name": "test_template",
        "title_template": "Test {title}",
        "message_template": "Test message for {user}",
        "default_type": "info",
        "default_priority": "normal",
        "variables": ["title", "user"],
    }
    default_data.update(kwargs)
    return NotificationTemplate(**default_data)


# Markers for different test types
pytestmark = [
    pytest.mark.unit,  # Default marker for all tests
]
