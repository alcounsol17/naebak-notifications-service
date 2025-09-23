"""
نماذج API للتوثيق التلقائي باستخدام Flask-RESTX
"""
from flask_restx import fields


def create_api_models(api):
    """إنشاء نماذج API للتوثيق"""
    
    # نموذج الإشعار
    notification_model = api.model('Notification', {
        'id': fields.Integer(description='معرف الإشعار', example=1),
        'user_id': fields.String(description='معرف المستخدم', example='user123'),
        'title': fields.String(required=True, description='عنوان الإشعار', example='إشعار مهم'),
        'content': fields.String(required=True, description='محتوى الإشعار', example='هذا إشعار تجريبي'),
        'type': fields.String(description='نوع الإشعار', example='info', enum=['info', 'warning', 'error', 'success']),
        'priority': fields.String(description='أولوية الإشعار', example='medium', enum=['low', 'medium', 'high', 'urgent']),
        'category': fields.String(description='فئة الإشعار', example='general'),
        'is_read': fields.Boolean(description='هل تم قراءة الإشعار', example=False),
        'is_archived': fields.Boolean(description='هل تم أرشفة الإشعار', example=False),
        'created_at': fields.DateTime(description='تاريخ الإنشاء'),
        'updated_at': fields.DateTime(description='تاريخ آخر تحديث'),
        'expires_at': fields.DateTime(description='تاريخ انتهاء الصلاحية'),
        'metadata': fields.Raw(description='بيانات إضافية')
    })
    
    # نموذج إنشاء إشعار
    notification_create_model = api.model('NotificationCreate', {
        'user_id': fields.String(description='معرف المستخدم', example='user123'),
        'title': fields.String(required=True, description='عنوان الإشعار', example='إشعار مهم'),
        'content': fields.String(required=True, description='محتوى الإشعار', example='هذا إشعار تجريبي'),
        'type': fields.String(description='نوع الإشعار', example='info', enum=['info', 'warning', 'error', 'success']),
        'priority': fields.String(description='أولوية الإشعار', example='medium', enum=['low', 'medium', 'high', 'urgent']),
        'category': fields.String(description='فئة الإشعار', example='general'),
        'expires_at': fields.DateTime(description='تاريخ انتهاء الصلاحية'),
        'metadata': fields.Raw(description='بيانات إضافية')
    })
    
    # نموذج تحديث إشعار
    notification_update_model = api.model('NotificationUpdate', {
        'is_read': fields.Boolean(description='تحديد حالة القراءة'),
        'is_archived': fields.Boolean(description='تحديد حالة الأرشفة'),
        'action': fields.String(description='الإجراء المطلوب', enum=['mark_read', 'mark_unread', 'dismiss', 'archive'])
    })
    
    # نموذج الإشعارات المجمعة
    bulk_notifications_model = api.model('BulkNotifications', {
        'notifications': fields.List(fields.Nested(notification_create_model), required=True, description='قائمة الإشعارات')
    })
    
    # نموذج القالب
    template_model = api.model('NotificationTemplate', {
        'id': fields.Integer(description='معرف القالب', example=1),
        'name': fields.String(required=True, description='اسم القالب', example='welcome_template'),
        'title_template': fields.String(required=True, description='قالب العنوان', example='مرحباً {{name}}'),
        'content_template': fields.String(required=True, description='قالب المحتوى', example='أهلاً بك {{name}} في منصة نائبك'),
        'default_type': fields.String(description='النوع الافتراضي', example='info'),
        'default_priority': fields.String(description='الأولوية الافتراضية', example='medium'),
        'default_category': fields.String(description='الفئة الافتراضية', example='general'),
        'is_active': fields.Boolean(description='هل القالب نشط', example=True),
        'created_at': fields.DateTime(description='تاريخ الإنشاء'),
        'updated_at': fields.DateTime(description='تاريخ آخر تحديث')
    })
    
    # نموذج إنشاء قالب
    template_create_model = api.model('TemplateCreate', {
        'name': fields.String(required=True, description='اسم القالب', example='welcome_template'),
        'title_template': fields.String(required=True, description='قالب العنوان', example='مرحباً {{name}}'),
        'content_template': fields.String(required=True, description='قالب المحتوى', example='أهلاً بك {{name}} في منصة نائبك'),
        'default_type': fields.String(description='النوع الافتراضي', example='info'),
        'default_priority': fields.String(description='الأولوية الافتراضية', example='medium'),
        'default_category': fields.String(description='الفئة الافتراضية', example='general'),
        'is_active': fields.Boolean(description='هل القالب نشط', example=True)
    })
    
    # نموذج فحص الصحة
    health_model = api.model('HealthCheck', {
        'status': fields.String(description='حالة الخدمة', example='healthy'),
        'service': fields.String(description='اسم الخدمة', example='naebak-notifications-service'),
        'version': fields.String(description='إصدار الخدمة', example='2.0.0'),
        'timestamp': fields.DateTime(description='وقت الفحص'),
        'database': fields.Raw(description='حالة قاعدة البيانات'),
        'redis': fields.Raw(description='حالة Redis'),
        'system': fields.Raw(description='معلومات النظام')
    })
    
    # نموذج الإحصائيات
    stats_model = api.model('ServiceStats', {
        'service': fields.String(description='اسم الخدمة', example='naebak-notifications-service'),
        'version': fields.String(description='إصدار الخدمة', example='2.0.0'),
        'total_notifications': fields.Integer(description='إجمالي الإشعارات', example=1000),
        'active_notifications': fields.Integer(description='الإشعارات النشطة', example=150),
        'read_notifications': fields.Integer(description='الإشعارات المقروءة', example=800),
        'unread_notifications': fields.Integer(description='الإشعارات غير المقروءة', example=200),
        'uptime_seconds': fields.Float(description='وقت التشغيل بالثواني', example=86400.5),
        'system': fields.Raw(description='معلومات النظام'),
        'timestamp': fields.DateTime(description='وقت الإحصائية')
    })
    
    # نموذج الخطأ
    error_model = api.model('Error', {
        'error': fields.String(description='رسالة الخطأ', example='حدث خطأ في النظام'),
        'code': fields.Integer(description='رمز الخطأ', example=400),
        'timestamp': fields.DateTime(description='وقت حدوث الخطأ')
    })
    
    # نموذج الاستجابة الناجحة
    success_model = api.model('Success', {
        'message': fields.String(description='رسالة النجاح', example='تم تنفيذ العملية بنجاح'),
        'data': fields.Raw(description='البيانات المرجعة'),
        'timestamp': fields.DateTime(description='وقت الاستجابة')
    })
    
    return {
        'notification': notification_model,
        'notification_create': notification_create_model,
        'notification_update': notification_update_model,
        'bulk_notifications': bulk_notifications_model,
        'template': template_model,
        'template_create': template_create_model,
        'health': health_model,
        'stats': stats_model,
        'error': error_model,
        'success': success_model
    }
