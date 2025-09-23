"""
نظام المصادقة والتفويض باستخدام JWT
"""
import os
from datetime import datetime, timedelta
from functools import wraps

import jwt
import structlog
from flask import current_app, request
from flask_restx import abort

logger = structlog.get_logger()


class JWTAuth:
    """فئة إدارة JWT"""
    
    def __init__(self, app=None):
        self.app = app
        if app is not None:
            self.init_app(app)
    
    def init_app(self, app):
        """تهيئة JWT مع التطبيق"""
        app.config.setdefault('JWT_SECRET_KEY', os.getenv('JWT_SECRET_KEY', 'your-secret-key-change-in-production'))
        app.config.setdefault('JWT_ALGORITHM', 'HS256')
        app.config.setdefault('JWT_ACCESS_TOKEN_EXPIRES', timedelta(hours=1))
        app.config.setdefault('JWT_REFRESH_TOKEN_EXPIRES', timedelta(days=30))
    
    def generate_token(self, user_id, role='user', permissions=None):
        """إنشاء JWT token"""
        if permissions is None:
            permissions = []
        
        payload = {
            'user_id': user_id,
            'role': role,
            'permissions': permissions,
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
        }
        
        token = jwt.encode(
            payload,
            current_app.config['JWT_SECRET_KEY'],
            algorithm=current_app.config['JWT_ALGORITHM']
        )
        
        logger.info("JWT token generated", user_id=user_id, role=role)
        return token
    
    def verify_token(self, token):
        """التحقق من صحة JWT token"""
        try:
            payload = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=[current_app.config['JWT_ALGORITHM']]
            )
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("JWT token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid JWT token", error=str(e))
            return None
    
    def get_current_user(self):
        """جلب المستخدم الحالي من JWT"""
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return None
        
        try:
            token = auth_header.split(' ')[1]  # Bearer <token>
            payload = self.verify_token(token)
            return payload
        except (IndexError, AttributeError):
            return None


# إنشاء instance عام
jwt_auth = JWTAuth()


def token_required(f):
    """Decorator للتحقق من وجود token صالح"""
    @wraps(f)
    def decorated(*args, **kwargs):
        user = jwt_auth.get_current_user()
        if not user:
            abort(401, "Authentication required")
        
        # إضافة معلومات المستخدم إلى request
        request.current_user = user
        return f(*args, **kwargs)
    
    return decorated


def admin_required(f):
    """Decorator للتحقق من صلاحيات الإدارة"""
    @wraps(f)
    def decorated(*args, **kwargs):
        user = jwt_auth.get_current_user()
        if not user:
            abort(401, "Authentication required")
        
        if user.get('role') not in ['admin', 'super_admin']:
            abort(403, "Admin privileges required")
        
        request.current_user = user
        return f(*args, **kwargs)
    
    return decorated


def permission_required(permission):
    """Decorator للتحقق من صلاحية محددة"""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = jwt_auth.get_current_user()
            if not user:
                abort(401, "Authentication required")
            
            user_permissions = user.get('permissions', [])
            if permission not in user_permissions and user.get('role') != 'super_admin':
                abort(403, f"Permission '{permission}' required")
            
            request.current_user = user
            return f(*args, **kwargs)
        
        return decorated
    return decorator


def optional_auth(f):
    """Decorator للمصادقة الاختيارية"""
    @wraps(f)
    def decorated(*args, **kwargs):
        user = jwt_auth.get_current_user()
        request.current_user = user  # قد يكون None
        return f(*args, **kwargs)
    
    return decorated


def get_user_context():
    """جلب سياق المستخدم الحالي"""
    user = getattr(request, 'current_user', None)
    if user:
        return {
            'user_id': user.get('user_id'),
            'role': user.get('role'),
            'permissions': user.get('permissions', [])
        }
    return None


def can_access_notification(notification, user_context=None):
    """التحقق من إمكانية الوصول للإشعار"""
    if user_context is None:
        user_context = get_user_context()
    
    if not user_context:
        return False
    
    # Super admin يمكنه الوصول لكل شيء
    if user_context.get('role') == 'super_admin':
        return True
    
    # Admin يمكنه الوصول لكل شيء
    if user_context.get('role') == 'admin':
        return True
    
    # المستخدم العادي يمكنه الوصول لإشعاراته فقط
    if notification.user_id == user_context.get('user_id'):
        return True
    
    # التحقق من الصلاحيات الخاصة
    permissions = user_context.get('permissions', [])
    if 'read_all_notifications' in permissions:
        return True
    
    return False


def can_modify_notification(notification, user_context=None):
    """التحقق من إمكانية تعديل الإشعار"""
    if user_context is None:
        user_context = get_user_context()
    
    if not user_context:
        return False
    
    # Super admin يمكنه تعديل كل شيء
    if user_context.get('role') == 'super_admin':
        return True
    
    # Admin يمكنه تعديل كل شيء
    if user_context.get('role') == 'admin':
        return True
    
    # المستخدم العادي يمكنه تعديل إشعاراته فقط (قراءة/أرشفة)
    if notification.user_id == user_context.get('user_id'):
        return True
    
    # التحقق من الصلاحيات الخاصة
    permissions = user_context.get('permissions', [])
    if 'modify_all_notifications' in permissions:
        return True
    
    return False


def can_create_notifications(user_context=None):
    """التحقق من إمكانية إنشاء إشعارات"""
    if user_context is None:
        user_context = get_user_context()
    
    if not user_context:
        return False
    
    # Super admin و admin يمكنهما إنشاء إشعارات
    if user_context.get('role') in ['super_admin', 'admin']:
        return True
    
    # التحقق من الصلاحيات الخاصة
    permissions = user_context.get('permissions', [])
    if 'create_notifications' in permissions:
        return True
    
    return False


def can_manage_templates(user_context=None):
    """التحقق من إمكانية إدارة القوالب"""
    if user_context is None:
        user_context = get_user_context()
    
    if not user_context:
        return False
    
    # Super admin و admin يمكنهما إدارة القوالب
    if user_context.get('role') in ['super_admin', 'admin']:
        return True
    
    # التحقق من الصلاحيات الخاصة
    permissions = user_context.get('permissions', [])
    if 'manage_templates' in permissions:
        return True
    
    return False


def get_accessible_notifications_query(base_query, user_context=None):
    """تصفية الاستعلام بناءً على صلاحيات المستخدم"""
    if user_context is None:
        user_context = get_user_context()
    
    if not user_context:
        return base_query.filter(False)  # لا يمكن الوصول لأي شيء
    
    # Super admin و admin يمكنهما رؤية كل شيء
    if user_context.get('role') in ['super_admin', 'admin']:
        return base_query
    
    # التحقق من الصلاحيات الخاصة
    permissions = user_context.get('permissions', [])
    if 'read_all_notifications' in permissions:
        return base_query
    
    # المستخدم العادي يرى إشعاراته فقط
    from models import Notification
    return base_query.filter(Notification.user_id == user_context.get('user_id'))
