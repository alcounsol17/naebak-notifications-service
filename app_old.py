import json
import os
import uuid
from datetime import datetime, timedelta

import redis
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# Redis configuration
redis_host = os.getenv("REDIS_HOST", "localhost")
redis_port = int(os.getenv("REDIS_PORT", 6379))
redis_db = int(os.getenv("REDIS_DB", 1))  # Use different DB than visitor counter

try:
    r = redis.Redis(
        host=redis_host, port=redis_port, db=redis_db, decode_responses=True
    )
    r.ping()
    print("✅ Connected to Redis successfully")
except redis.ConnectionError:
    print("❌ Failed to connect to Redis")
    r = None


@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    redis_status = "connected" if r and r.ping() else "disconnected"
    return jsonify(
        {
            "status": "healthy",
            "service": "naebak-notifications-service",
            "redis": redis_status,
            "timestamp": datetime.now().isoformat(),
        }
    )


@app.route("/notifications", methods=["POST"])
def create_notification():
    """Create a new notification"""
    if not r:
        return jsonify({"error": "Redis not available"}), 503

    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON data provided"}), 400

        # Required fields
        title = data.get("title")
        message = data.get("message")

        if not title or not message:
            return jsonify({"error": "title and message are required"}), 400

        # Optional fields
        notification_type = data.get("type", "info")  # info, success, warning, error
        priority = data.get("priority", "normal")  # low, normal, high, urgent
        target_user = data.get("target_user")  # specific user ID or None for broadcast
        category = data.get("category", "general")
        expires_at = data.get("expires_at")  # ISO format datetime
        action_url = data.get("action_url")  # URL for action button

        # Generate notification ID
        notification_id = str(uuid.uuid4())

        # Create notification object
        notification = {
            "id": notification_id,
            "title": title,
            "message": message,
            "type": notification_type,
            "priority": priority,
            "category": category,
            "target_user": target_user,
            "action_url": action_url,
            "created_at": datetime.now().isoformat(),
            "expires_at": expires_at,
            "read": False,
            "dismissed": False,
        }

        # Store notification
        notification_key = f"notification:{notification_id}"
        r.hset(notification_key, mapping=notification)

        # Set expiration if provided
        if expires_at:
            try:
                expire_time = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                ttl = int((expire_time - datetime.now()).total_seconds())
                if ttl > 0:
                    r.expire(notification_key, ttl)
            except:
                pass  # Invalid date format, no expiration set
        else:
            # Default expiration: 30 days
            r.expire(notification_key, 30 * 24 * 3600)

        # Add to user's notification list or global list
        if target_user:
            user_list_key = f"user_notifications:{target_user}"
            r.lpush(user_list_key, notification_id)
            r.expire(user_list_key, 30 * 24 * 3600)
        else:
            # Broadcast notification
            r.lpush("global_notifications", notification_id)
            r.ltrim("global_notifications", 0, 999)  # Keep last 1000 notifications

        # Add to category list
        category_key = f"category_notifications:{category}"
        r.lpush(category_key, notification_id)
        r.ltrim(category_key, 0, 499)  # Keep last 500 per category

        # Add to priority queue if high priority
        if priority in ["high", "urgent"]:
            priority_key = f"priority_notifications:{priority}"
            r.lpush(priority_key, notification_id)
            r.ltrim(priority_key, 0, 99)  # Keep last 100 high priority

        return jsonify(
            {
                "success": True,
                "notification_id": notification_id,
                "notification": notification,
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/notifications", methods=["GET"])
def get_notifications():
    """Get notifications with filtering options"""
    if not r:
        return jsonify({"error": "Redis not available"}), 503

    try:
        user_id = request.args.get("user_id")
        category = request.args.get("category")
        priority = request.args.get("priority")
        notification_type = request.args.get("type")
        unread_only = request.args.get("unread_only", "false").lower() == "true"
        limit = int(request.args.get("limit", 50))

        notification_ids = []

        # Get notification IDs based on filters
        if user_id:
            notification_ids = r.lrange(f"user_notifications:{user_id}", 0, limit - 1)
        elif category:
            notification_ids = r.lrange(
                f"category_notifications:{category}", 0, limit - 1
            )
        elif priority in ["high", "urgent"]:
            notification_ids = r.lrange(
                f"priority_notifications:{priority}", 0, limit - 1
            )
        else:
            notification_ids = r.lrange("global_notifications", 0, limit - 1)

        # Fetch notification details
        notifications = []
        for notification_id in notification_ids:
            notification_key = f"notification:{notification_id}"
            notification_data = r.hgetall(notification_key)

            if notification_data:
                # Convert string values back to appropriate types
                notification_data["read"] = (
                    notification_data.get("read", "False") == "True"
                )
                notification_data["dismissed"] = (
                    notification_data.get("dismissed", "False") == "True"
                )

                # Apply additional filters
                if (
                    notification_type
                    and notification_data.get("type") != notification_type
                ):
                    continue

                if unread_only and notification_data["read"]:
                    continue

                notifications.append(notification_data)

        return jsonify(
            {
                "notifications": notifications,
                "count": len(notifications),
                "filters": {
                    "user_id": user_id,
                    "category": category,
                    "priority": priority,
                    "type": notification_type,
                    "unread_only": unread_only,
                },
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/notifications/<notification_id>", methods=["GET"])
def get_notification(notification_id):
    """Get a specific notification"""
    if not r:
        return jsonify({"error": "Redis not available"}), 503

    try:
        notification_key = f"notification:{notification_id}"
        notification_data = r.hgetall(notification_key)

        if not notification_data:
            return jsonify({"error": "Notification not found"}), 404

        # Convert string values back to appropriate types
        notification_data["read"] = notification_data.get("read", "False") == "True"
        notification_data["dismissed"] = (
            notification_data.get("dismissed", "False") == "True"
        )

        return jsonify(
            {"notification": notification_data, "timestamp": datetime.now().isoformat()}
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/notifications/<notification_id>/read", methods=["POST"])
def mark_as_read(notification_id):
    """Mark notification as read"""
    if not r:
        return jsonify({"error": "Redis not available"}), 503

    try:
        notification_key = f"notification:{notification_id}"

        if not r.exists(notification_key):
            return jsonify({"error": "Notification not found"}), 404

        r.hset(notification_key, "read", "True")

        return jsonify(
            {
                "success": True,
                "notification_id": notification_id,
                "action": "marked_as_read",
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/notifications/<notification_id>/dismiss", methods=["POST"])
def dismiss_notification(notification_id):
    """Dismiss notification"""
    if not r:
        return jsonify({"error": "Redis not available"}), 503

    try:
        notification_key = f"notification:{notification_id}"

        if not r.exists(notification_key):
            return jsonify({"error": "Notification not found"}), 404

        r.hset(notification_key, "dismissed", "True")

        return jsonify(
            {
                "success": True,
                "notification_id": notification_id,
                "action": "dismissed",
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/notifications/stats", methods=["GET"])
def get_notification_stats():
    """Get notification statistics"""
    if not r:
        return jsonify({"error": "Redis not available"}), 503

    try:
        user_id = request.args.get("user_id")

        # Get total notifications
        if user_id:
            total_notifications = r.llen(f"user_notifications:{user_id}")
            notification_ids = r.lrange(f"user_notifications:{user_id}", 0, -1)
        else:
            total_notifications = r.llen("global_notifications")
            notification_ids = r.lrange("global_notifications", 0, -1)

        # Count read/unread
        read_count = 0
        unread_count = 0
        dismissed_count = 0

        for notification_id in notification_ids:
            notification_key = f"notification:{notification_id}"
            notification_data = r.hgetall(notification_key)

            if notification_data:
                if notification_data.get("read", "False") == "True":
                    read_count += 1
                else:
                    unread_count += 1

                if notification_data.get("dismissed", "False") == "True":
                    dismissed_count += 1

        # Get priority counts
        high_priority = r.llen("priority_notifications:high")
        urgent_priority = r.llen("priority_notifications:urgent")

        return jsonify(
            {
                "stats": {
                    "total_notifications": total_notifications,
                    "read_count": read_count,
                    "unread_count": unread_count,
                    "dismissed_count": dismissed_count,
                    "high_priority": high_priority,
                    "urgent_priority": urgent_priority,
                },
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/", methods=["GET"])
def index():
    """Service information"""
    return jsonify(
        {
            "service": "Naebak Notifications Service",
            "version": "1.0.0",
            "description": "Manages user notifications using Redis",
            "endpoints": {
                "POST /notifications": "Create a new notification",
                "GET /notifications": "Get notifications with filtering",
                "GET /notifications/<id>": "Get specific notification",
                "POST /notifications/<id>/read": "Mark notification as read",
                "POST /notifications/<id>/dismiss": "Dismiss notification",
                "GET /notifications/stats": "Get notification statistics",
                "GET /health": "Health check",
            },
            "redis_status": "connected" if r and r.ping() else "disconnected",
        }
    )


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)
