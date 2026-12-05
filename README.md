# Project Agent — سامانه هوشمند کنترل پروژه و CBS

**Project Agent** پلتفرم تحت‌وب **Project Controls** برای شرکت‌های مهندسی، پیمانکاری و مشاور است:  
**WBS · CBS · EVM · گزارش روزانه کارگاه · کانسرن با کنترل دسترسی · تاریخ جلالی · Multi-tenant**

هدف: آماده‌ی **داده واقعی**، جذب کاربر، و جلوتر از نرم‌افزارهای صرفاً تسک‌محور یا اکسل‌محور.

---

## چرا از رقبا متمایز است؟

| قابلیت | Project Agent | بسیاری از رقبا |
|--------|----------|----------------|
| Earned Value (CPI/SPI/EAC/S-Curve) | ✅ | محدود / ندارد |
| CBS + قرارداد + صورت‌وضعیت + Excel | ✅ | جزئی |
| گزارش روزانه با تأیید قبل از اعمال پیشرفت | ✅ | نادر |
| کانسرن با visibility (خصوصی/پروژه/مدیران/شرکت) | ✅ | ندارد |
| تقویم جلالی بومی | ✅ | ضعیف |
| RBAC + Multi-tenant | ✅ | متغیر |
| Docker + `/health` + هدرهای امنیتی | ✅ | — |

---

## امکانات اصلی

### کنترل پروژه
- WBS / CBS سلسله‌مراتبی
- EVM: PV, EV, AC, CPI, SPI, EAC, TCPI + S-Curve
- داشبورد پیشرفت فیزیکی، زمانی و مالی
- CPM نسخه ۲: روابط FS/SS/FF/SF، وقفه/هم‌پوشانی، ES/EF/LS/LF، شناوری کل و مسیر بحرانی (روزهای تقویمی)

### گزارش روزانه (Daily Report)
- ثبت توسط پیمانکار/گروه اجرایی
- گردش: پیش‌نویس → ارسال → بررسی → تأیید / رد / اصلاح
- اعمال پیشرفت روی آیتم‌ها **فقط پس از تأیید**

### کانسرن‌ها (Concerns)
- دسته‌بندی: فنی، زمان، هزینه، ایمنی، کیفیت، قراردادی، …
- اولویت و وضعیت (باز تا بسته / ارجاع)
- **کنترل مشاهده** در چهار سطح
- نظرات (عمومی / داخلی مدیران) + تاریخچه

### قرارداد و آیتم
- قرارداد، الحاقیه، آیتم، Import Excel / Export CSV

### امنیت و استقرار
- جستجوی سراسری پروژه‌ها / گزارش روزانه / کانسرن
- اینباکس عملیاتی (گزارش در انتظار تأیید + کانسرن بحرانی)
- داشبورد با KPI واقعی (قرارداد، تأخیر، کانسرن باز)
- 2FA، RBAC، CSRF، هدرهای امنیتی
- PostgreSQL توصیه‌شده، Docker، Gunicorn
- `GET /health` برای مانیتورینگ

---

## پیش‌نیاز

- Python 3.10+
- PostgreSQL (production) یا SQLite (توسعه)
- Docker (اختیاری)

---

## نصب توسعه

```bash
git clone https://github.com/Tahmoures54/ProjectAgent.git
cd ProjectAgent
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # SECRET_KEY را عوض کنید
python app.py
```

http://127.0.0.1:5000

جداول جدید (گزارش روزانه، کانسرن) در حالت توسعه با `create_all` ساخته می‌شوند.

---

## Production

مسیر پشتیبانی‌شده برای داده واقعی Docker و PostgreSQL است، نه Vercel.

```bash
cp .env.example .env
# SECRET_KEY و POSTGRES_PASSWORD را با مقادیر تصادفی یکتا جایگزین کنید.
docker compose up -d --build
curl http://127.0.0.1:5000/health
```

Compose بدون مقدار صریح `POSTGRES_PASSWORD` اصلاً بالا نمی‌آید؛ رمز پیش‌فرض قابل حدس ندارد. پورت Gunicorn فقط روی `127.0.0.1:5000` میزبان bind می‌شود و از اینترنت مستقیم در دسترس نیست. Compose سرویس `db` را بالا می‌آورد، یک‌بار `flask db upgrade` را اجرا می‌کند و بعد Gunicorn را بالا می‌آورد. `DATABASE_URL` داخل Compose همیشه به همان Postgres است و آدرس Neon داخل `.env` را برای این حالت نادیده می‌گیرد.

ورود روی HTTP ساده فقط وقتی کار می‌کند که `SESSION_COOKIE_SECURE=0` باشد. پشت TLS آن را `1` کنید. نمونه Nginx با گواهی در [`deploy/nginx/nginx.tls.conf`](deploy/nginx/nginx.tls.conf) است:

```bash
# بعد از گذاشتن fullchain.pem و privkey.pem در deploy/nginx/ssl
# volume فایل تنظیمات Nginx را از `nginx.conf` به `nginx.tls.conf` تغییر دهید؛ پورت‌های 80 و 443 در Compose منتشر شده‌اند. سپس:
docker compose --profile edge up -d --build
```

- هرگز `.env` واقعی را commit نکنید
- `PMS_AUTO_CREATE_DB` در پروداکشن باید `0` بماند
- مهاجرت را از چند ورکر همزمان اجرا نکنید

پرداخت شرکت‌های داخل ایران صورتحساب دستی است. `STRIPE_ENABLED` پیش‌فرض `false` است.

---

## Vercel

Vercel فقط دمو است. نوار زرد بالای صفحه همین را می‌گوید. داده شرکت را آنجا نگذارید؛ فایل‌سیستم تابع نوشتنی نیست و مهاجرت نباید در cold start اجرا شود.

اگر دمو را وصل می‌کنید، فایل `.env` در گیت نیست. بدون متغیرهای محیطی تابع با `FUNCTION_INVOCATION_FAILED` می‌میرد. کلیدها را از [`.env.example`](./.env.example) در Environment Variables بگذارید. حداقل: `PMS_ENV=production`، `SECRET_KEY`، `DATABASE_URL` یا `POSTGRES_URL`، `OWNER_EMAIL`.

SQLite روی Vercel کار نمی‌کند. اگر URL با `postgres://` شروع شود، برنامه آن را به `postgresql+psycopg2://` تبدیل می‌کند.

---

## راهنمای بهره‌برداری و دامنه قابلیت‌ها

- [چک‌لیست انتشار و Runbook پروداکشن](docs/PRODUCTION_RELEASE_RUNBOOK.md) — پیکربندی امن، استقرار، مهاجرت، پشتیبان‌گیری، بازیابی و آزمون پس از انتشار.
- [ماتریس قابلیت‌های کنترل پروژه](docs/PROJECT_CONTROLS_CAPABILITY_MATRIX.md) — تفکیک قابلیت‌های موجود از مواردی که هنوز نیازمند توسعه و پذیرش هستند.
- [برنامه اجرایی اتاق فکر](docs/THINK_TANK_EXECUTION_PLAN.md) — اولویت‌ها، شواهد، موانع انتشار و معیارهای پذیرش مرحله‌ای.\n- [تصمیمات طراحی صفحه اصلی](docs/HOMEPAGE_DESIGN.md) — جایگاه محصول، اصول طراحی، ممیزی ادعاها و معیارهای پذیرش صفحه اصلی.
- [مرجع فرمول‌ها و کیفیت دادهٔ EVM](docs/EVM_FORMULA_REFERENCE.md) — فرمول‌ها، قواعد دادهٔ ناقص، تاریخ برش هزینه و محدودیت‌های محاسبات.

**توجه:** تا زمانی که شواهد CI روی PostgreSQL، تمرین بازیابی پشتیبان، TLS، پایش عملیاتی و آزمون ایزولاسیون مستأجرها ثبت نشده باشد، این پروژه را برای داده واقعی مشتریان تأییدشده تلقی نکنید. Vercel در وضعیت فعلی محیط دمو است؛ استقرار اصلی مطابق Runbook با Docker و PostgreSQL انجام می‌شود.

---

## نقش‌ها (RBAC)

| نقش | کاربرد |
|-----|--------|
| owner / admin | پلتفرم |
| company_admin | کل شرکت |
| manager | پروژه + تأیید گزارش + کانسرن |
| contractor | گزارش روزانه + ثبت کانسرن |
| viewer | مشاهده |

---

## ساختار کلیدی

```
pms_app/
  blueprints/   auth, projects, contracts, items, daily_reports, concerns, billing, ...
  models/       Project, ContractItem, DailyReport, Concern, ...
  utils/        evm, security, jalali, entitlements
```

---

## تست

```bash
pytest -q
```

---

**Project Agent** — کنترل پروژه را حرفه‌ای، بومی و قابل دفاع کنید.
