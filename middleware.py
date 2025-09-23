"""
Middleware للأمان والمراقبة
"""
import time
import uuid
from datetime import datetime
from functools import wraps

import structlog
from flask import g, jsonify, request

logger = structlog.get_logger()


class SecurityMiddleware:
    """Middleware الأمان"""

    def __init__(self, app=None):
        self.app = app
        if app is not None:
            self.init_app(app)

    def init_app(self, app):
        """تهيئة الـ middleware"""
        app.before_request(self.before_request)
        app.after_request(self.after_request)

    def before_request(self):
        """معالجة ما قبل الطلب"""
        # Generate correlation ID
        g.correlation_id = str(uuid.uuid4())
        g.start_time = time.time()

        # Security headers validation
        self._validate_content_type()
        self._validate_content_length()
        self._check_suspicious_patterns()

        logger.info(
            "Request started",
            correlation_id=g.correlation_id,
            method=request.method,
            path=request.path,
            remote_addr=request.remote_addr,
            user_agent=request.headers.get("User-Agent", "Unknown"),
        )

    def after_request(self, response):
        """معالجة ما بعد الطلب"""
        duration = time.time() - g.start_time

        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Correlation-ID"] = g.correlation_id

        # Log response
        logger.info(
            "Request completed",
            correlation_id=g.correlation_id,
            method=request.method,
            path=request.path,
            status_code=response.status_code,
            duration=duration,
            response_size=len(response.get_data()),
        )

        return response

    def _validate_content_type(self):
        """التحقق من نوع المحتوى"""
        if request.method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("Content-Type", "")
            if not content_type.startswith("application/json"):
                logger.warning(
                    "Invalid content type",
                    content_type=content_type,
                    correlation_id=g.correlation_id,
                )

    def _validate_content_length(self):
        """التحقق من حجم المحتوى"""
        content_length = request.headers.get("Content-Length", type=int)
        if content_length and content_length > 16 * 1024 * 1024:  # 16MB
            logger.warning(
                "Large request detected",
                content_length=content_length,
                correlation_id=g.correlation_id,
            )

    def _check_suspicious_patterns(self):
        """فحص الأنماط المشبوهة"""
        suspicious_patterns = [
            "script",
            "javascript:",
            "vbscript:",
            "onload=",
            "onerror=",
            "eval(",
            "alert(",
            "document.cookie",
            "window.location",
            "union select",
            "drop table",
            "insert into",
            "delete from",
        ]

        # Check URL
        url_lower = request.url.lower()
        for pattern in suspicious_patterns:
            if pattern in url_lower:
                logger.warning(
                    "Suspicious pattern in URL",
                    pattern=pattern,
                    url=request.url,
                    correlation_id=g.correlation_id,
                )
                break

        # Check headers
        for header_name, header_value in request.headers:
            if header_value:
                header_lower = header_value.lower()
                for pattern in suspicious_patterns:
                    if pattern in header_lower:
                        logger.warning(
                            "Suspicious pattern in header",
                            pattern=pattern,
                            header=header_name,
                            correlation_id=g.correlation_id,
                        )
                        break


def require_auth(f):
    """Decorator للتحقق من المصادقة"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get("Authorization")

        if not auth_header:
            logger.warning(
                "Missing authorization header",
                correlation_id=getattr(g, "correlation_id", "unknown"),
            )
            return jsonify({"error": "Authorization header required"}), 401

        if not auth_header.startswith("Bearer "):
            logger.warning(
                "Invalid authorization format",
                correlation_id=getattr(g, "correlation_id", "unknown"),
            )
            return jsonify({"error": "Invalid authorization format"}), 401

        token = auth_header.split(" ")[1]

        # TODO: Validate token with auth service
        # For now, just check if token exists
        if not token:
            logger.warning(
                "Empty token", correlation_id=getattr(g, "correlation_id", "unknown")
            )
            return jsonify({"error": "Invalid token"}), 401

        # Store user info in g for use in the request
        g.user_id = "user_from_token"  # Extract from token
        g.user_role = "user"  # Extract from token

        return f(*args, **kwargs)

    return decorated_function


def require_admin(f):
    """Decorator للتحقق من صلاحيات الإدارة"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not hasattr(g, "user_role") or g.user_role != "admin":
            logger.warning(
                "Admin access denied",
                user_id=getattr(g, "user_id", "unknown"),
                user_role=getattr(g, "user_role", "unknown"),
                correlation_id=getattr(g, "correlation_id", "unknown"),
            )
            return jsonify({"error": "Admin access required"}), 403

        return f(*args, **kwargs)

    return decorated_function


def rate_limit_key():
    """مفتاح Rate limiting مخصص"""
    # Use user ID if authenticated, otherwise IP
    if hasattr(g, "user_id"):
        return f"user:{g.user_id}"
    return f"ip:{request.remote_addr}"


class RequestValidator:
    """فئة التحقق من الطلبات"""

    @staticmethod
    def validate_uuid(uuid_string):
        """التحقق من صحة UUID"""
        try:
            uuid.UUID(uuid_string)
            return True
        except ValueError:
            return False

    @staticmethod
    def validate_notification_data(data):
        """التحقق من بيانات الإشعار"""
        required_fields = ["title", "message"]

        for field in required_fields:
            if field not in data or not data[field]:
                return False, f"Missing required field: {field}"

        # Validate title length
        if len(data["title"]) > 255:
            return False, "Title too long (max 255 characters)"

        # Validate message length
        if len(data["message"]) > 5000:
            return False, "Message too long (max 5000 characters)"

        # Validate type
        valid_types = ["info", "success", "warning", "error"]
        if "type" in data and data["type"] not in valid_types:
            return False, f"Invalid type. Must be one of: {valid_types}"

        # Validate priority
        valid_priorities = ["low", "normal", "high", "urgent"]
        if "priority" in data and data["priority"] not in valid_priorities:
            return False, f"Invalid priority. Must be one of: {valid_priorities}"

        return True, None

    @staticmethod
    def sanitize_input(data):
        """تنظيف البيانات المدخلة"""
        if isinstance(data, dict):
            sanitized = {}
            for key, value in data.items():
                if isinstance(value, str):
                    # Remove potentially dangerous characters
                    value = value.replace("<", "&lt;").replace(">", "&gt;")
                    value = value.replace('"', "&quot;").replace("'", "&#x27;")
                    value = value.strip()
                sanitized[key] = value
            return sanitized

        return data


class MonitoringMiddleware:
    """Middleware المراقبة"""

    def __init__(self, app=None):
        self.app = app
        self.request_count = 0
        self.error_count = 0
        self.start_time = time.time()

        if app is not None:
            self.init_app(app)

    def init_app(self, app):
        """تهيئة middleware المراقبة"""
        app.before_request(self.before_request)
        app.after_request(self.after_request)

    def before_request(self):
        """معالجة ما قبل الطلب"""
        self.request_count += 1
        g.request_start_time = time.time()

    def after_request(self, response):
        """معالجة ما بعد الطلب"""
        duration = time.time() - g.request_start_time

        # Count errors
        if response.status_code >= 400:
            self.error_count += 1

        # Add monitoring headers
        response.headers["X-Request-ID"] = getattr(g, "correlation_id", "unknown")
        response.headers["X-Response-Time"] = f"{duration:.3f}s"

        # Log slow requests
        if duration > 1.0:  # Requests taking more than 1 second
            logger.warning(
                "Slow request detected",
                method=request.method,
                path=request.path,
                duration=duration,
                correlation_id=getattr(g, "correlation_id", "unknown"),
            )

        return response

    def get_stats(self):
        """الحصول على إحصائيات المراقبة"""
        uptime = time.time() - self.start_time
        error_rate = (
            (self.error_count / self.request_count * 100)
            if self.request_count > 0
            else 0
        )

        return {
            "uptime_seconds": uptime,
            "total_requests": self.request_count,
            "total_errors": self.error_count,
            "error_rate_percent": round(error_rate, 2),
            "requests_per_second": round(self.request_count / uptime, 2)
            if uptime > 0
            else 0,
        }
