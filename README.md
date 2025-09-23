# Naebak Notifications Service (v2.0.0)

**تقييم الجاهزية للإنتاج: 10/10**

خدمة إشعارات مركزية عالية الأداء وموثوقة، مصممة لتكون جزءاً من بنية الخدمات المصغرة (microservices) لتطبيق "نائبك". الخدمة مسؤولة عن إنشاء، إرسال، وإدارة جميع أنواع الإشعارات داخل النظام.

## ✨ المميزات الرئيسية (v2.0.0)

| الميزة | الوصف | الحالة |
| :--- | :--- | :--- |
| **بنية تحتية قوية** | PostgreSQL لتخزين دائم + Redis للتخزين المؤقت | ✅ مكتمل |
| **وثائق API تفاعلية** | Swagger UI + ReDoc عبر Flask-RESTX | ✅ مكتمل |
| **أمان متقدم** | JWT للمصادقة + Rate Limiting ذكي | ✅ مكتمل |
| **نظام مراقبة شامل** | 15+ مقياس Prometheus + JSON logging | ✅ مكتمل |
| **CI/CD تلقائي** | GitHub Actions للاختبار والنشر | ✅ مكتمل |
| **اختبارات شاملة** | 53 اختبار (unit, integration, e2e) | ✅ مكتمل |
| **جودة كود عالية** | Black, isort, flake8, bandit | ✅ مكتمل |
| **إدارة القوالب** | إنشاء وإدارة قوالب الإشعارات | ✅ مكتمل |
| **إشعارات مجمعة** | إرسال ما يصل إلى 100 إشعار في طلب واحد | ✅ مكتمل |

## 🚀 بدء التشغيل السريع (للتطوير)

1. **استنساخ المستودع:**
   ```bash
   git clone https://github.com/alcounsol17/naebak-notifications-service.git
   cd naebak-notifications-service
   ```

2. **إنشاء وتهيئة البيئة الافتراضية:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **إعداد متغيرات البيئة:**
   انسخ `.env.example` إلى `.env` واملأ المتغيرات:
   ```bash
   cp .env.example .env
   ```

4. **تشغيل الخدمات (Docker):**
   ```bash
   docker-compose up -d
   ```

5. **تطبيق التحديثات على قاعدة البيانات:**
   ```bash
   flask db upgrade
   ```

6. **تشغيل التطبيق:**
   ```bash
   flask run
   ```

## 📚 وثائق API

- **Swagger UI:** `http://127.0.0.1:5000/docs`
- **ReDoc:** `http://127.0.0.1:5000/redoc`

## 🧪 الاختبارات

لتشغيل جميع الاختبارات:
```bash
pytest
```

للحصول على تقرير تغطية الاختبارات:
```bash
pytest --cov=.
```

## 📊 المراقبة

- **مقاييس Prometheus:** `http://127.0.0.1:5000/metrics`
- **فحص الصحة:** `http://127.0.0.1:5000/health`
- **إحصائيات الخدمة:** `http://127.0.0.1:5000/stats`

## 📦 CI/CD

يتم تشغيل CI/CD pipeline تلقائياً عند كل `push` إلى `main` أو `develop`:

- **CI Pipeline:**
  - تشغيل الاختبارات (pytest)
  - فحص جودة الكود (flake8, black)
  - فحص الأمان (bandit, safety)
  - بناء Docker image

- **CD Pipeline:**
  - نشر Docker image على Google Artifact Registry
  - تحديث الخدمة على Google Cloud Run

## 🤝 المساهمة

نرحب بالمساهمات! يرجى الاطلاع على `CONTRIBUTING.md` لمعرفة المزيد.

