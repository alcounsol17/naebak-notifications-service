"""
خدمة الإشعارات المحسنة - نائبك
"""
import os
import time
from datetime import datetime, timedelta

import psutil
import redis
import structlog
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_restx import Api
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from werkzeug.exceptions import BadRequest, InternalServerError, NotFound

from config import config
from models import Notification, NotificationStats, NotificationTemplate, db
from schemas import (
    bulk_notification_schema,
    health_check_schema,
    notification_query_schema,
    notification_schema,
    notification_stats_schema,
    notification_template_render_schema,
    notification_template_schema,
    notification_templates_schema,
    notification_update_schema,
    notifications_schema,
)

# Metrics
NOTIFICATION_COUNTER = Counter(
    "notifications_total", "Total notifications", ["type", "priority"]
)
NOTIFICATION_HISTOGRAM = Histogram(
    "notification_duration_seconds", "Notification processing time"
)
ACTIVE_NOTIFICATIONS = Gauge("active_notifications", "Active notifications count")
API_REQUESTS = Counter(
    "api_requests_total", "Total API requests", ["method", "endpoint", "status"]
)
API_DURATION = Histogram("api_request_duration_seconds", "API request duration")

# Logger
logger = structlog.get_logger()


# Application factory
def create_app(config_name=None):
    """إنشاء تطبيق Flask"""

    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development")

    app = Flask(__name__)
    app.config.from_object(config[config_name])

    # Initialize extensions
    db.init_app(app)
    migrate = Migrate(app, db)
    CORS(app, origins=app.config["CORS_ORIGINS"])

    # Rate limiting
    app.limiter = Limiter(
        key_func=get_remote_address,
        default_limits=["100 per hour"]
    )
    app.limiter.init_app(app)

    # Redis connection
    try:
        redis_client = redis.Redis.from_url(app.config["REDIS_URL"])
        redis_client.ping()
        app.redis = redis_client
        logger.info("Connected to Redis successfully")
    except redis.ConnectionError:
        logger.error("Failed to connect to Redis")
        app.redis = None

    # Flask-RESTX API Documentation
    api = Api(
        app,
        version='2.0.0',
        title='خدمة الإشعارات - نائبك',
        description='خدمة مصغرة شاملة لإدارة الإشعارات في منصة نائبك',
        doc='/docs/',
        prefix='/docs-api'  # استخدام prefix منفصل للتوثيق فقط
    )

    # Logging configuration
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Request tracking middleware
    @app.before_request
    def before_request():
        request.start_time = time.time()
        logger.info(
            "Request started",
            method=request.method,
            path=request.path,
            remote_addr=request.remote_addr,
        )

    @app.after_request
    def after_request(response):
        duration = time.time() - request.start_time

        # Update metrics
        API_REQUESTS.labels(
            method=request.method,
            endpoint=request.endpoint or "unknown",
            status=response.status_code,
        ).inc()

        API_DURATION.observe(duration)

        logger.info(
            "Request completed",
            method=request.method,
            path=request.path,
            status_code=response.status_code,
            duration=duration,
        )

        return response

    # Error handlers
    @app.errorhandler(400)
    def bad_request(error):
        return (
            jsonify(
                {
                    "error": "Bad Request",
                    "message": str(error.description),
                    "timestamp": datetime.utcnow().isoformat(),
                }
            ),
            400,
        )

    @app.errorhandler(404)
    def not_found(error):
        return (
            jsonify(
                {
                    "error": "Not Found",
                    "message": "The requested resource was not found",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            ),
            404,
        )

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return (
            jsonify(
                {
                    "error": "Internal Server Error",
                    "message": "An unexpected error occurred",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            ),
            500,
        )

    # Routes
    @app.route("/")
    def index():
        """معلومات الخدمة"""
        return jsonify(
            {
                "service": "Naebak Notifications Service",
                "version": "2.0.0",
                "description": "Enhanced notifications service with PostgreSQL and Redis",
                "features": [
                    "PostgreSQL database storage",
                    "Redis caching and queuing",
                    "Rate limiting",
                    "Prometheus metrics",
                    "Structured logging",
                    "Template system",
                    "Bulk operations",
                    "Multi-channel delivery",
                ],
                "endpoints": {
                    "POST /api/v1/notifications": "Create notification",
                    "GET /api/v1/notifications": "List notifications",
                    "GET /api/v1/notifications/<id>": "Get notification",
                    "PUT /api/v1/notifications/<id>": "Update notification",
                    "DELETE /api/v1/notifications/<id>": "Delete notification",
                    "POST /api/v1/notifications/bulk": "Bulk create notifications",
                    "GET /api/v1/templates": "List templates",
                    "POST /api/v1/templates": "Create template",
                    "GET /api/v1/stats": "Get statistics",
                    "GET /health": "Health check",
                    "GET /metrics": "Prometheus metrics",
                },
                "database_status": "connected" if db.engine else "disconnected",
                "redis_status": "connected" if app.redis else "disconnected",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

    @app.route("/health")
    def health_check():
        """فحص صحة الخدمة"""
        start_time = time.time()
        health_data = {
            "status": "healthy",
            "service": "naebak-notifications-service",
            "version": "2.0.0",
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Database check
        try:
            db.session.execute(db.text("SELECT 1"))
            health_data["database"] = {
                "status": "connected",
                "response_time_ms": round((time.time() - start_time) * 1000, 2),
            }
        except Exception as e:
            health_data["database"] = {"status": "error", "error": str(e)}
            health_data["status"] = "unhealthy"

        # Redis check
        if app.redis:
            try:
                redis_start = time.time()
                app.redis.ping()
                health_data["redis"] = {
                    "status": "connected",
                    "response_time_ms": round((time.time() - redis_start) * 1000, 2),
                }
            except Exception as e:
                health_data["redis"] = {"status": "error", "error": str(e)}
                health_data["status"] = "unhealthy"
        else:
            health_data["redis"] = {"status": "not_configured"}
            # Redis is optional, don't mark as unhealthy

        # System metrics
        process = psutil.Process()
        health_data["system"] = {
            "uptime_seconds": time.time() - process.create_time(),
            "memory_usage_mb": round(process.memory_info().rss / 1024 / 1024, 2),
            "cpu_usage_percent": process.cpu_percent(),
        }

        status_code = 200 if health_data["status"] == "healthy" else 503
        return jsonify(health_data), status_code

    @app.route("/metrics")
    def metrics():
        """مقاييس Prometheus"""
        # Update active notifications gauge
        try:
            active_count = Notification.query.filter_by(is_archived=False).count()
            ACTIVE_NOTIFICATIONS.set(active_count)
        except:
            pass

        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    # API v1 routes
    @app.route("/api/v1/notifications", methods=["POST"])
    @app.limiter.limit("10 per minute")
    def create_notification():
        """إنشاء إشعار جديد"""
        try:
            with NOTIFICATION_HISTOGRAM.time():
                # Validate input
                data = notification_schema.load(request.json)

                # Create notification
                notification = Notification(**data)
                db.session.add(notification)
                db.session.commit()

                # Update metrics
                NOTIFICATION_COUNTER.labels(
                    type=notification.type, priority=notification.priority
                ).inc()

                # Cache in Redis if available
                if app.redis:
                    try:
                        app.redis.setex(
                            f"notification:{notification.id}",
                            3600,  # 1 hour TTL
                            notification_schema.dumps(notification.to_dict()),
                        )
                    except:
                        pass  # Redis caching is optional

                logger.info(
                    "Notification created",
                    notification_id=notification.id,
                    type=notification.type,
                    priority=notification.priority,
                )

                return (
                    jsonify(
                        {
                            "success": True,
                            "notification": notification.to_dict(),
                            "timestamp": datetime.utcnow().isoformat(),
                        }
                    ),
                    201,
                )

        except Exception as e:
            db.session.rollback()
            logger.error("Failed to create notification", error=str(e))
            return jsonify({"error": str(e)}), 400

    @app.route("/api/v1/notifications", methods=["GET"])
    @app.limiter.limit("100 per minute")
    def list_notifications():
        """قائمة الإشعارات مع الفلترة"""
        try:
            # Validate query parameters
            query_data = notification_query_schema.load(request.args)

            # Build query
            query = Notification.query.filter_by(is_archived=False)

            if query_data.get("user_id"):
                query = query.filter_by(target_user_id=query_data["user_id"])

            if query_data.get("category"):
                query = query.filter_by(category=query_data["category"])

            if query_data.get("type"):
                query = query.filter_by(type=query_data["type"])

            if query_data.get("priority"):
                query = query.filter_by(priority=query_data["priority"])

            if query_data.get("unread_only"):
                query = query.filter_by(is_read=False)

            if query_data.get("start_date"):
                query = query.filter(
                    Notification.created_at >= query_data["start_date"]
                )

            if query_data.get("end_date"):
                query = query.filter(Notification.created_at <= query_data["end_date"])

            # Apply pagination
            total = query.count()
            notifications = (
                query.order_by(Notification.created_at.desc())
                .offset(query_data.get("offset", 0))
                .limit(query_data.get("limit", 50))
                .all()
            )

            return jsonify(
                {
                    "notifications": [n.to_dict() for n in notifications],
                    "total": total,
                    "count": len(notifications),
                    "filters": query_data,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        except Exception as e:
            logger.error("Failed to list notifications", error=str(e))
            return jsonify({"error": str(e)}), 400

    @app.route("/api/v1/notifications/<notification_id>", methods=["GET"])
    def get_notification(notification_id):
        """الحصول على إشعار محدد"""
        try:
            # Try Redis cache first
            if app.redis:
                try:
                    cached = app.redis.get(f"notification:{notification_id}")
                    if cached:
                        return jsonify(
                            {
                                "notification": notification_schema.loads(cached),
                                "source": "cache",
                                "timestamp": datetime.utcnow().isoformat(),
                            }
                        )
                except:
                    pass

            # Fallback to database
            notification = Notification.query.get_or_404(notification_id)

            return jsonify(
                {
                    "notification": notification.to_dict(),
                    "source": "database",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        except Exception as e:
            logger.error(
                "Failed to get notification",
                notification_id=notification_id,
                error=str(e),
            )
            return jsonify({"error": str(e)}), 404

    @app.route("/api/v1/notifications/<notification_id>", methods=["PUT"])
    @app.limiter.limit("20 per minute")
    def update_notification(notification_id):
        """تحديث إشعار"""
        try:
            notification = Notification.query.get_or_404(notification_id)

            # Validate update data
            update_data = notification_update_schema.load(request.json)

            # Apply updates
            for key, value in update_data.items():
                setattr(notification, key, value)

            # Set timestamps
            if update_data.get("is_read") and not notification.read_at:
                notification.read_at = datetime.utcnow()

            if update_data.get("is_dismissed") and not notification.dismissed_at:
                notification.dismissed_at = datetime.utcnow()

            db.session.commit()

            # Update cache
            if app.redis:
                try:
                    app.redis.delete(f"notification:{notification_id}")
                except:
                    pass

            logger.info(
                "Notification updated",
                notification_id=notification_id,
                updates=update_data,
            )

            return jsonify(
                {
                    "success": True,
                    "notification": notification.to_dict(),
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        except Exception as e:
            db.session.rollback()
            logger.error(
                "Failed to update notification",
                notification_id=notification_id,
                error=str(e),
            )
            # Check if it's a 404 error
            if "404 Not Found" in str(e):
                return jsonify({"error": "Notification not found"}), 404
            return jsonify({"error": str(e)}), 400

    @app.route("/api/v1/notifications/stats", methods=["GET"])
    def get_stats():
        """إحصائيات الإشعارات"""
        try:
            user_id = request.args.get("user_id")
            days = int(request.args.get("days", 7))

            # Base query
            query = Notification.query
            if user_id:
                query = query.filter_by(target_user_id=user_id)

            # Date range
            start_date = datetime.utcnow() - timedelta(days=days)
            query = query.filter(Notification.created_at >= start_date)

            # Calculate stats
            total = query.count()
            read_count = query.filter_by(is_read=True).count()
            dismissed_count = query.filter_by(is_dismissed=True).count()

            # By type
            type_stats = {}
            for notification_type in ["info", "success", "warning", "error"]:
                type_stats[notification_type] = query.filter_by(
                    type=notification_type
                ).count()

            # By priority
            priority_stats = {}
            for priority in ["low", "normal", "high", "urgent"]:
                priority_stats[priority] = query.filter_by(priority=priority).count()

            return jsonify(
                {
                    "stats": {
                        "total": total,
                        "read": read_count,
                        "dismissed": dismissed_count,
                        "unread": total - read_count,
                        "read_rate": round(
                            (read_count / total * 100) if total > 0 else 0, 2
                        ),
                        "by_type": type_stats,
                        "by_priority": priority_stats,
                    },
                    "period_days": days,
                    "user_id": user_id,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        except Exception as e:
            logger.error("Failed to get stats", error=str(e))
            return jsonify({"error": str(e)}), 400

    # Monitoring routes
    @app.route("/monitoring/health")
    def detailed_health():
        """فحص صحة مفصل"""
        return health_check()

    @app.route("/monitoring/stats")
    def service_stats():
        """إحصائيات الخدمة"""
        try:
            process = psutil.Process()
            stats = {
                "service": "naebak-notifications-service",
                "version": "2.0.0",
                "total_notifications": Notification.query.count(),
                "active_notifications": Notification.query.filter_by(is_archived=False).count(),
                "read_notifications": Notification.query.filter_by(is_read=True).count(),
                "unread_notifications": Notification.query.filter_by(is_read=False).count(),
                "uptime_seconds": time.time() - process.create_time(),
                "system": {
                    "memory_usage_mb": round(process.memory_info().rss / 1024 / 1024, 2),
                    "cpu_usage_percent": process.cpu_percent(),
                },
                "timestamp": datetime.utcnow().isoformat(),
            }
            return jsonify(stats)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    return app


# Create app instance
app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
