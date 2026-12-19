# سند طراحی سامانه مدیریت باشگاه ورزشی

## ۱. نمای کلی

این پروژه یک برنامهٔ ترمینالی (CLI) برای مدیریت باشگاه ورزشی با سه نقش **مدیر**، **مربی** و **عضو** است.
هدف، تمرین مفاهیم پایتون (ساختمان داده، تابع، شی‌گرایی، کار با فایل، مدیریت خطا، اعتبارسنجی با Regex،
دکوراتور و Generator) در قالب یک پروژهٔ واقعی است. هیچ فریم‌ورک یا پایگاه داده‌ای استفاده نمی‌شود و
اطلاعات در فایل‌های JSON و TXT ذخیره می‌شوند.

## ۲. ساختار پوشه‌ها

```
sports-club-management/
├── main.py                     # نقطهٔ شروع برنامه
├── Bank.py                     # اعتبارسنجی کارت بانکی (ضمیمهٔ پروژه)
├── requirements.txt
├── README.md
├── docs/
│   ├── design.md               # همین سند
│   └── flowchart.md            # نمودارهای جریان (Mermaid)
├── app/
│   ├── __init__.py
│   ├── models.py               # کلاس‌های دامنه (User, Hall, GroupClass, ...)
│   ├── exceptions.py           # خطاهای اختصاصی برنامه
│   ├── validators.py           # اعتبارسنجی با Regex
│   ├── decorators.py           # دکوراتور @log_action
│   ├── generators.py           # Generator ها برای پیمایش و فیلتر داده‌ها
│   ├── audit.py                # ثبت فعالیت‌ها در logs.txt
│   ├── storage.py              # لایهٔ ذخیره‌سازی (JSON/TXT) و داده‌های اولیه
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── user_service.py
│   │   ├── hall_service.py
│   │   ├── class_service.py
│   │   ├── subscription_service.py
│   │   ├── wallet_service.py
│   │   ├── registration_service.py
│   │   ├── program_service.py
│   │   └── report_service.py
│   └── ui/
│       ├── common.py           # ابزارهای ورودی/خروجی و منوها
│       ├── start_menu.py
│       ├── admin_panel.py
│       ├── coach_panel.py
│       └── member_panel.py
├── data/                       # داده‌های زمان اجرا (در گیت نگهداری نمی‌شود)
└── tests/                      # تست‌های واحد و یکپارچه (unittest / pytest)
```

## ۳. معماری لایه‌ای

```
┌─────────────────────────────────────────────┐
│  UI Layer (app/ui)                          │  منوها، ورودی/خروجی، پیام‌ها
├─────────────────────────────────────────────┤
│  Service Layer (app/services)               │  منطق کسب‌وکار، اعتبارسنجی، دسترسی‌ها
├─────────────────────────────────────────────┤
│  Domain Models (app/models.py)              │  ساختار داده‌ها و رفتارهای پایه
├─────────────────────────────────────────────┤
│  Storage Layer (app/storage.py)             │  خواندن/نوشتن JSON و TXT
└─────────────────────────────────────────────┘
```

- **UI** هیچ‌گاه مستقیم با فایل‌ها کار نمی‌کند و فقط سرویس‌ها را صدا می‌زند.
- **Services** قوانین کسب‌وکار و اعتبارسنجی‌ها را اعمال می‌کنند و خطاهای دامنه پرتاب می‌کنند.
- **Storage** فقط خواندن/نوشتن و داده‌های اولیه را بر عهده دارد.

## ۴. نمودار کلاس‌ها

```mermaid
classDiagram
    class User {
        +str name
        +str username
        +str password_hash
        +str email
        +bool active
        +str created_at
        +verify_password(raw) bool
    }
    class Admin
    class Coach
    class Member {
        +int wallet_balance
    }
    class Hall {
        +int id
        +str name
        +int capacity
        +list~str~ equipment
        +bool active
    }
    class GroupClass {
        +int id
        +str title
        +str sport
        +str coach_username
        +int hall_id
        +str day
        +str time
        +int capacity
        +bool active
    }
    class Registration {
        +int id
        +int class_id
        +str member_username
        +str registered_at
        +bool active
        +str tracking_code
    }
    class Payment {
        +int id
        +str member_username
        +str plan_key
        +str plan_title
        +int amount
        +str payment_date
        +str start_date
        +str end_date
        +str tracking_code
        +str source
    }
    class Exercise {
        +str name
        +int sets
        +int reps
        +int rest_seconds
        +str description
    }
    class TrainingProgram {
        +int class_id
        +str member_username
        +list~Exercise~ exercises
        +str updated_at
    }
    class Transaction {
        +str tracking_code
        +str username
        +str kind
        +int amount
        +str date
        +str description
    }

    User <|-- Admin
    User <|-- Coach
    User <|-- Member
    GroupClass "1" --> "1" Hall : hall_id
    GroupClass "*" --> "1" Coach : coach_username
    Registration "*" --> "1" GroupClass : class_id
    Registration "*" --> "1" Member : member_username
    TrainingProgram "*" --> "1" GroupClass : class_id
    TrainingProgram "*" --> "1" Member : member_username
    TrainingProgram "1" *-- "*" Exercise
    Transaction "*" --> "1" Member : username
    Payment "*" --> "1" Member : member_username
```

## ۵. فایل‌های داده

همهٔ فایل‌ها در پوشهٔ `data/` قرار می‌گیرند و در اولین اجرای برنامه به‌صورت خودکار با داده‌های اولیه ساخته می‌شوند.

| فایل | قالب | محتوا |
|------|------|-------|
| `users.json` | JSON | مدیر، مربیان و اعضا (رمز به‌صورت SHA-256) |
| `halls.json` | JSON | سالن‌ها و تجهیزات |
| `classes.json` | JSON | کلاس‌های گروهی |
| `registrations.json` | JSON | ثبت‌نام‌ها (تاریخچه حفظ می‌شود) |
| `payments.json` | JSON | پرداخت‌ها/اشتراک‌ها با تاریخ شروع، پایان و شماره پیگیری |
| `programs.json` | JSON | برنامه‌های تمرینی هر (کلاس، عضو) |
| `transactions.txt` | TXT | تراکنش‌های کیف پول: `کدپیگیری\|نام‌کاربری\|نوع\|مبلغ\|تاریخ\|توضیح` |
| `logs.txt` | TXT | گزارش فعالیت‌های مهم (دکوراتور `@log_action`) |
| `members_report.txt` | TXT | خروجی «فیلتر اعضا»: اطلاعات همهٔ اعضا و مربیان |

نوشتن فایل‌ها به‌صورت اتمیک (نوشتن در فایل موقت و جایگزینی) انجام می‌شود تا احتمال خرابی داده کم شود.

## ۶. قوانین کسب‌وکار کلیدی

### ورود و حساب‌ها
- مدیر، مربی و عضو با نام کاربری و رمز عبور وارد می‌شوند؛ رمز عبور با SHA-256 مقایسه می‌شود.
- حساب غیرفعال اجازهٔ ورود ندارد (اطلاعات آن حذف نمی‌شود).
- در تمام منوها عدد `0` برای بازگشت/انصراف در نظر گرفته شده است.

### کاربران
- فقط مدیر می‌تواند مربی و عضو بسازد یا ویرایش کند.
- نام کاربری یکتاست و با Regex اعتبارسنجی می‌شود.
- رمز عبور باید حداقل یک حرف انگلیسی، یک عدد و یکی از `@` یا `&` داشته باشد.
- ایمیل باید `@` و `.` در بخش دامنه داشته باشد.

### سالن‌ها و کلاس‌ها
- سالن غیرفعال برای ایجاد/ویرایش کلاس قابل انتخاب نیست.
- کلاس فقط با مربی فعال و سالن فعال ساخته می‌شود.
- کلاس‌ها حذف فیزیکی نمی‌شوند؛ فقط فعال/غیرفعال می‌شوند.
- کلاس غیرفعال یا تکمیل‌شده قابل ثبت‌نام نیست.
- ظرفیت باقی‌مانده = ظرفیت کل − تعداد ثبت‌نام‌های فعال.

### اشتراک و کیف پول
- پلن‌ها: یک‌ماهه (۳۰ روز)، سه‌ماهه (۹۰ روز)، شش‌ماهه (۱۸۰ روز) با قیمت‌های مشخص در `models.py`.
- پرداخت از کیف پول: بررسی کافی بودن موجودی → کسر مبلغ → محاسبهٔ تاریخ شروع/پایان → ثبت پرداخت و تراکنش → تولید شماره پیگیری.
- تمدید: اگر اشتراک فعلی فعال باشد، شروع دورهٔ جدید از روز بعد از پایان دورهٔ فعلی است؛ در غیر این صورت از امروز شروع می‌شود.
- شارژ کیف پول فقط پس از اعتبارسنجی موفق کارت با فایل رسمی `Bank.py` انجام می‌شود. رابط این فایل:
  `API.validate(card, exp_month, exp_year, password, cvv2)` و `API.pay(card, exp_month, exp_year, password, cvv2, amount)`.
  شرایط کارت معتبر: شمارهٔ کارت ۱۶ رقمی، ماه انقضا ۱ تا ۱۲، سال انقضا ۱۴۰۳ تا ۱۴۰۸، رمز دوم ۶ رقمی و `CVV2` سه رقمی.
  در صورت خطا، `ValueError` از `Bank.py` گرفته می‌شود و به پیام فارسی مناسب تبدیل می‌شود؛ موجودی و تراکنش‌ها تغییری نمی‌کنند.
  شناسهٔ پرداخت برگشتی از بانک در توضیح تراکنش شارژ ثبت می‌شود.
- شماره پیگیری: عدد تصادفی ۱۲ رقمی یکتا در کل سیستم.

### ثبت‌نام در کلاس
- پیش‌شرط: اشتراک فعال + کلاس فعال + ظرفیت آزاد + عدم ثبت‌نام فعال تکراری.
- انصراف: رکورد حفظ می‌شود و فقط `active` آن `False` می‌شود.
- ثبت‌نام مجدد پس از انصراف، رکورد جدید می‌سازد و سابقهٔ قبلی حفظ می‌شود.

### خطاها و پایداری
- همهٔ خطاهای دامنه از `ClubError` مشتق می‌شوند (`ValidationError`، `DuplicateError`، `NotFoundError`، `AuthenticationError`، `PermissionDeniedError`، `InsufficientBalanceError`، `StorageError`).
- لایهٔ UI این خطاها را می‌گیرد و پیام قابل فهم نمایش می‌دهد؛ برنامه با ورودی نامعتبر متوقف نمی‌شود.
- ویرایش‌ها در سرویس‌ها ابتدا به‌طور کامل اعتبارسنجی می‌شوند و سپس روی شیء اعمال می‌شوند تا خطای میانی، تغییر نیمه‌کاره ایجاد نکند.
- خطاهای خواندن/نوشتن فایل به `StorageError` تبدیل می‌شوند و در `main.py` به‌صورت کنترل‌شده نمایش داده می‌شوند.

### برنامهٔ تمرینی
- مربی فقط برای کلاس‌های خودش و فقط برای اعضایی که در آن کلاس ثبت‌نام فعال دارند برنامه می‌سازد.
- هر حرکت: نام، تعداد ست (>۰)، تعداد تکرار (>۰)، زمان استراحت (ثانیه، ≥۰) و توضیح.

## ۷. موارد امتیازی پیاده‌سازی‌شده

- دکوراتور `@log_action` برای ثبت فعالیت‌های مهم در `data/logs.txt`
- Generator ها در `app/generators.py` (اعضای فعال، کلاس‌های یک مربی، اعضای یک کلاس و ...)
- خروجی «فیلتر اعضا» در `data/members_report.txt` شامل همهٔ اعضا و مربیان
- گزارش‌های پیشرفته: تعداد ثبت‌نام هر کلاس، درآمد به تفکیک نوع اشتراک، پرتعدادترین کلاس
