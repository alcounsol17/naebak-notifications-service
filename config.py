"""
إعدادات خدمة الإشعارات
"""
import os
from datetime import timedelta


class Config:
    """إعدادات أساسية"""

    # Flask settings
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"

    # Database settings
    DATABASE_URL = os.getenv(
        "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/notifications_db"
    )
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_size": 10,
        "pool_recycle": 3600,
        "pool_pre_ping": True,
        "max_overflow": 20,
    }

    # Redis settings
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB = int(os.getenv("REDIS_DB", 0))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")

    # Celery settings
    CELERY_BROKER_URL = REDIS_URL
    CELERY_RESULT_BACKEND = REDIS_URL
    CELERY_TASK_SERIALIZER = "json"
    CELERY_RESULT_SERIALIZER = "json"
    CELERY_ACCEPT_CONTENT = ["json"]
    CELERY_TIMEZONE = "UTC"
    CELERY_ENABLE_UTC = True

    # Rate limiting settings
    RATELIMIT_STORAGE_URL = REDIS_URL
    RATELIMIT_DEFAULT = "100 per hour"
    RATELIMIT_HEADERS_ENABLED = True

    # Notification settings
    NOTIFICATION_SETTINGS = {
        "DEFAULT_EXPIRY_DAYS": 30,
        "MAX_NOTIFICATIONS_PER_USER": 1000,
        "MAX_GLOBAL_NOTIFICATIONS": 10000,
        "MAX_CATEGORY_NOTIFICATIONS": 500,
        "MAX_PRIORITY_NOTIFICATIONS": 100,
        "CLEANUP_INTERVAL_HOURS": 24,
        "BATCH_SIZE": 100,
    }

    # Logging settings
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = "json"

    # Security settings
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB

    # Monitoring settings
    METRICS_ENABLED = os.getenv("METRICS_ENABLED", "True").lower() == "true"
    HEALTH_CHECK_TIMEOUT = 5

    # External services
    AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL")
    EMAIL_SERVICE_URL = os.getenv("EMAIL_SERVICE_URL")
    SMS_SERVICE_URL = os.getenv("SMS_SERVICE_URL")
    PUSH_SERVICE_URL = os.getenv("PUSH_SERVICE_URL")


class DevelopmentConfig(Config):
    """إعدادات التطوير"""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/notifications_dev_db",
    )


class TestingConfig(Config):
    """إعدادات الاختبار"""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}  # Remove pool settings for SQLite
    REDIS_URL = "redis://localhost:6379/15"  # Use different DB for tests
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False


class ProductionConfig(Config):
    """إعدادات الإنتاج"""

    DEBUG = False

    # Enhanced security for production
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Production logging
    LOG_LEVEL = "WARNING"

    # Production rate limiting
    RATELIMIT_DEFAULT = "50 per hour"


# Configuration mapping
config = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
