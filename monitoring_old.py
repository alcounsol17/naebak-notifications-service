"""
نظام المراقبة والمقاييس المتقدم
"""
import time
from datetime import datetime, timedelta

import psutil
import structlog
from flask import g, jsonify, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
)

logger = structlog.get_logger()

# Prometheus Metrics
# Counters
NOTIFICATION_CREATED = Counter(
    "notifications_created_total",
    "Total notifications created",
    ["type", "priority", "category"],
)
NOTIFICATION_READ = Counter(
    "notifications_read_total", "Total notifications read", ["type", "priority"]
)
NOTIFICATION_DISMISSED = Counter(
    "notifications_dismissed_total",
    "Total notifications dismissed",
    ["type", "priority"],
)
NOTIFICATION_EXPIRED = Counter(
    "notifications_expired_total", "Total notifications expired", ["type", "category"]
)

API_REQUESTS_TOTAL = Counter(
    "api_requests_total", "Total API requests", ["method", "endpoint", "status_code"]
)
API_ERRORS_TOTAL = Counter(
    "api_errors_total", "Total API errors", ["method", "endpoint", "error_type"]
)

CACHE_OPERATIONS = Counter(
    "cache_operations_total", "Total cache operations", ["operation", "result"]
)
DATABASE_OPERATIONS = Counter(
    "database_operations_total", "Total database operations", ["operation", "table"]
)

# Histograms
API_REQUEST_DURATION = Histogram(
    "api_request_duration_seconds", "API request duration", ["method", "endpoint"]
)
NOTIFICATION_PROCESSING_TIME = Histogram(
    "notification_processing_seconds", "Notification processing time", ["operation"]
)
DATABASE_QUERY_DURATION = Histogram(
    "database_query_duration_seconds", "Database query duration", ["operation"]
)
CACHE_OPERATION_DURATION = Histogram(
    "cache_operation_duration_seconds", "Cache operation duration", ["operation"]
)

# Gauges
ACTIVE_NOTIFICATIONS = Gauge("active_notifications_total", "Total active notifications")
UNREAD_NOTIFICATIONS = Gauge("unread_notifications_total", "Total unread notifications")
HIGH_PRIORITY_NOTIFICATIONS = Gauge(
    "high_priority_notifications_total", "Total high priority notifications"
)
URGENT_NOTIFICATIONS = Gauge("urgent_notifications_total", "Total urgent notifications")

ACTIVE_CONNECTIONS = Gauge(
    "active_connections_total", "Total active database connections"
)
REDIS_CONNECTIONS = Gauge("redis_connections_total", "Total Redis connections")

SYSTEM_MEMORY_USAGE = Gauge("system_memory_usage_bytes", "System memory usage in bytes")
SYSTEM_CPU_USAGE = Gauge("system_cpu_usage_percent", "System CPU usage percentage")
PROCESS_MEMORY_USAGE = Gauge(
    "process_memory_usage_bytes", "Process memory usage in bytes"
)
PROCESS_CPU_USAGE = Gauge("process_cpu_usage_percent", "Process CPU usage percentage")

# Info
SERVICE_INFO = Info("service_info", "Service information")


class MetricsCollector:
    """جامع المقاييس"""

    def __init__(self, app=None, db=None, redis_client=None):
        self.app = app
        self.db = db
        self.redis_client = redis_client
        self.start_time = time.time()

        # Initialize service info
        SERVICE_INFO.info(
            {
                "version": "2.0.0",
                "service": "naebak-notifications-service",
                "environment": app.config.get("ENV", "development")
                if app
                else "unknown",
            }
        )

        if app:
            self.init_app(app)

    def init_app(self, app):
        """تهيئة جامع المقاييس"""
        # Register routes
        app.add_url_rule("/metrics", "metrics", self.metrics_endpoint)
        app.add_url_rule(
            "/monitoring/health", "detailed_health", self.detailed_health_check
        )
        app.add_url_rule("/monitoring/stats", "service_stats", self.service_stats)

        # Register middleware
        app.before_request(self.before_request)
        app.after_request(self.after_request)

        # Schedule periodic updates
        self.update_system_metrics()

    def before_request(self):
        """معالجة ما قبل الطلب"""
        g.request_start_time = time.time()

    def after_request(self, response):
        """معالجة ما بعد الطلب"""
        duration = time.time() - g.request_start_time

        # Update API metrics
        API_REQUESTS_TOTAL.labels(
            method=request.method,
            endpoint=request.endpoint or "unknown",
            status_code=response.status_code,
        ).inc()

        API_REQUEST_DURATION.labels(
            method=request.method, endpoint=request.endpoint or "unknown"
        ).observe(duration)

        # Track errors
        if response.status_code >= 400:
            error_type = (
                "client_error" if response.status_code < 500 else "server_error"
            )
            API_ERRORS_TOTAL.labels(
                method=request.method,
                endpoint=request.endpoint or "unknown",
                error_type=error_type,
            ).inc()

        return response

    def metrics_endpoint(self):
        """نقطة نهاية المقاييس"""
        # Update dynamic metrics before serving
        self.update_notification_metrics()
        self.update_system_metrics()

        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    def update_notification_metrics(self):
        """تحديث مقاييس الإشعارات"""
        if not self.db:
            return

        try:
            from models import Notification

            # Active notifications
            active_count = Notification.query.filter_by(is_archived=False).count()
            ACTIVE_NOTIFICATIONS.set(active_count)

            # Unread notifications
            unread_count = Notification.query.filter_by(
                is_read=False, is_archived=False
            ).count()
            UNREAD_NOTIFICATIONS.set(unread_count)

            # High priority notifications
            high_priority_count = Notification.query.filter_by(
                priority="high", is_archived=False
            ).count()
            HIGH_PRIORITY_NOTIFICATIONS.set(high_priority_count)

            # Urgent notifications
            urgent_count = Notification.query.filter_by(
                priority="urgent", is_archived=False
            ).count()
            URGENT_NOTIFICATIONS.set(urgent_count)

        except Exception as e:
            logger.error("Failed to update notification metrics", error=str(e))

    def update_system_metrics(self):
        """تحديث مقاييس النظام"""
        try:
            # System metrics
            memory = psutil.virtual_memory()
            SYSTEM_MEMORY_USAGE.set(memory.used)
            SYSTEM_CPU_USAGE.set(psutil.cpu_percent())

            # Process metrics
            process = psutil.Process()
            PROCESS_MEMORY_USAGE.set(process.memory_info().rss)
            PROCESS_CPU_USAGE.set(process.cpu_percent())

            # Database connections
            if self.db:
                try:
                    # This is a simplified way to get connection count
                    # In production, you might want to use database-specific queries
                    ACTIVE_CONNECTIONS.set(self.db.engine.pool.size())
                except:
                    pass

            # Redis connections
            if self.redis_client:
                try:
                    info = self.redis_client.info()
                    REDIS_CONNECTIONS.set(info.get("connected_clients", 0))
                except:
                    pass

        except Exception as e:
            logger.error("Failed to update system metrics", error=str(e))

    def detailed_health_check(self):
        """فحص صحة مفصل"""
        health_data = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "service": "naebak-notifications-service",
            "version": "2.0.0",
            "uptime_seconds": time.time() - self.start_time,
        }

        # Database health
        if self.db:
            try:
                start_time = time.time()
                self.db.session.execute("SELECT 1")
                db_response_time = (time.time() - start_time) * 1000

                health_data["database"] = {
                    "status": "healthy",
                    "response_time_ms": round(db_response_time, 2),
                    "connection_pool_size": self.db.engine.pool.size(),
                    "checked_out_connections": self.db.engine.pool.checkedout(),
                }
            except Exception as e:
                health_data["database"] = {"status": "unhealthy", "error": str(e)}
                health_data["status"] = "unhealthy"
        else:
            health_data["database"] = {"status": "not_configured"}

        # Redis health
        if self.redis_client:
            try:
                start_time = time.time()
                self.redis_client.ping()
                redis_response_time = (time.time() - start_time) * 1000

                redis_info = self.redis_client.info()
                health_data["redis"] = {
                    "status": "healthy",
                    "response_time_ms": round(redis_response_time, 2),
                    "connected_clients": redis_info.get("connected_clients", 0),
                    "used_memory": redis_info.get("used_memory_human", "unknown"),
                    "uptime_seconds": redis_info.get("uptime_in_seconds", 0),
                }
            except Exception as e:
                health_data["redis"] = {"status": "unhealthy", "error": str(e)}
                health_data["status"] = "unhealthy"
        else:
            health_data["redis"] = {"status": "not_configured"}

        # System health
        try:
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage("/")

            health_data["system"] = {
                "cpu_percent": psutil.cpu_percent(interval=1),
                "memory_percent": memory.percent,
                "memory_available_gb": round(memory.available / (1024**3), 2),
                "disk_percent": disk.percent,
                "disk_free_gb": round(disk.free / (1024**3), 2),
                "load_average": list(psutil.getloadavg())
                if hasattr(psutil, "getloadavg")
                else None,
            }

            # Health thresholds
            if memory.percent > 90 or disk.percent > 90:
                health_data["status"] = "degraded"
                health_data["warnings"] = []
                if memory.percent > 90:
                    health_data["warnings"].append(
                        f"High memory usage: {memory.percent}%"
                    )
                if disk.percent > 90:
                    health_data["warnings"].append(f"High disk usage: {disk.percent}%")

        except Exception as e:
            health_data["system"] = {"status": "error", "error": str(e)}

        # Application metrics
        try:
            if self.db:
                from models import Notification

                # Recent activity (last hour)
                one_hour_ago = datetime.utcnow() - timedelta(hours=1)
                recent_notifications = Notification.query.filter(
                    Notification.created_at >= one_hour_ago
                ).count()

                health_data["application"] = {
                    "recent_notifications_1h": recent_notifications,
                    "total_active_notifications": Notification.query.filter_by(
                        is_archived=False
                    ).count(),
                    "total_unread_notifications": Notification.query.filter_by(
                        is_read=False, is_archived=False
                    ).count(),
                }
        except Exception as e:
            health_data["application"] = {"status": "error", "error": str(e)}

        status_code = 200
        if health_data["status"] == "unhealthy":
            status_code = 503
        elif health_data["status"] == "degraded":
            status_code = 200  # Still serving but with warnings

        return jsonify(health_data), status_code

    def service_stats(self):
        """إحصائيات الخدمة"""
        try:
            stats = {
                "service": "naebak-notifications-service",
                "version": "2.0.0",
                "uptime_seconds": time.time() - self.start_time,
                "timestamp": datetime.utcnow().isoformat(),
            }

            # Database stats
            if self.db:
                try:
                    from models import Notification, NotificationTemplate

                    # Notification stats
                    total_notifications = Notification.query.count()
                    active_notifications = Notification.query.filter_by(
                        is_archived=False
                    ).count()
                    read_notifications = Notification.query.filter_by(
                        is_read=True
                    ).count()

                    # Recent activity
                    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
                    one_day_ago = datetime.utcnow() - timedelta(days=1)

                    recent_1h = Notification.query.filter(
                        Notification.created_at >= one_hour_ago
                    ).count()
                    recent_24h = Notification.query.filter(
                        Notification.created_at >= one_day_ago
                    ).count()

                    # By type
                    type_stats = {}
                    for notification_type in ["info", "success", "warning", "error"]:
                        type_stats[notification_type] = Notification.query.filter_by(
                            type=notification_type, is_archived=False
                        ).count()

                    # By priority
                    priority_stats = {}
                    for priority in ["low", "normal", "high", "urgent"]:
                        priority_stats[priority] = Notification.query.filter_by(
                            priority=priority, is_archived=False
                        ).count()

                    stats["notifications"] = {
                        "total": total_notifications,
                        "active": active_notifications,
                        "read": read_notifications,
                        "unread": active_notifications - read_notifications,
                        "read_rate_percent": round(
                            (read_notifications / total_notifications * 100)
                            if total_notifications > 0
                            else 0,
                            2,
                        ),
                        "recent_1h": recent_1h,
                        "recent_24h": recent_24h,
                        "by_type": type_stats,
                        "by_priority": priority_stats,
                    }

                    # Template stats
                    total_templates = NotificationTemplate.query.count()
                    active_templates = NotificationTemplate.query.filter_by(
                        is_active=True
                    ).count()

                    stats["templates"] = {
                        "total": total_templates,
                        "active": active_templates,
                    }

                except Exception as e:
                    stats["notifications"] = {"error": str(e)}

            # System stats
            try:
                process = psutil.Process()
                memory = psutil.virtual_memory()

                stats["system"] = {
                    "cpu_percent": psutil.cpu_percent(),
                    "memory_percent": memory.percent,
                    "process_memory_mb": round(
                        process.memory_info().rss / (1024**2), 2
                    ),
                    "process_cpu_percent": process.cpu_percent(),
                    "open_files": len(process.open_files()),
                    "threads": process.num_threads(),
                }
            except Exception as e:
                stats["system"] = {"error": str(e)}

            return jsonify(stats)

        except Exception as e:
            logger.error("Failed to get service stats", error=str(e))
            return jsonify({"error": str(e)}), 500

    # Metric helper methods
    def record_notification_created(self, notification_type, priority, category):
        """تسجيل إنشاء إشعار"""
        NOTIFICATION_CREATED.labels(
            type=notification_type, priority=priority, category=category
        ).inc()

    def record_notification_read(self, notification_type, priority):
        """تسجيل قراءة إشعار"""
        NOTIFICATION_READ.labels(type=notification_type, priority=priority).inc()

    def record_notification_dismissed(self, notification_type, priority):
        """تسجيل إخفاء إشعار"""
        NOTIFICATION_DISMISSED.labels(type=notification_type, priority=priority).inc()

    def record_cache_operation(self, operation, result):
        """تسجيل عملية تخزين مؤقت"""
        CACHE_OPERATIONS.labels(operation=operation, result=result).inc()

    def record_database_operation(self, operation, table):
        """تسجيل عملية قاعدة بيانات"""
        DATABASE_OPERATIONS.labels(operation=operation, table=table).inc()

    def time_notification_processing(self, operation):
        """قياس وقت معالجة الإشعار"""
        return NOTIFICATION_PROCESSING_TIME.labels(operation=operation).time()

    def time_database_query(self, operation):
        """قياس وقت استعلام قاعدة البيانات"""
        return DATABASE_QUERY_DURATION.labels(operation=operation).time()

    def time_cache_operation(self, operation):
        """قياس وقت عملية التخزين المؤقت"""
        return CACHE_OPERATION_DURATION.labels(operation=operation).time()


# Global metrics collector instance
metrics_collector = None


def init_metrics(app, db, redis_client):
    """تهيئة نظام المقاييس"""
    global metrics_collector
    metrics_collector = MetricsCollector(app, db, redis_client)
    return metrics_collector
