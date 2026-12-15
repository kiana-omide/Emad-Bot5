# EMAD × VIVA StoreBot

ربات فروش اشتراک تلگرام با پرداخت Telegram Stars و اتصال به EMAD / PasarGuard Panel.

## استقرار روی Railway

1. مخزن را به GitHub متصل کن و در Railway یک سرویس از روی همان مخزن بساز.
2. از Railway یک سرویس PostgreSQL به پروژه اضافه کن.
3. در Variables سرویس ربات، متغیرهای زیر را تعریف کن:
   - `BOT_TOKEN`
   - `ADMIN_ID` (شناسه عددی تلگرام؛ چند مدیر با کاما جدا شوند)
   - `EMAD_PANEL_URL` (با `https://` و بدون اسلش انتهایی)
   - `EMAD_API_KEY`
   - `DATABASE_URL` با مقدار Reference مربوط به PostgreSQL، معمولاً `${{Postgres.DATABASE_URL}}`
4. Deploy را اجرا کن. Railway از `Dockerfile` استفاده می‌کند.
5. لاگ‌ها را بررسی کن. مسیر سلامت سرویس `/health` است.

## نکات مهم

- توکن ربات و کلید پنل را در GitHub یا فایل `.env` کامیت نکن؛ فقط در Railway Variables نگه دار.
- اگر این مقادیر قبلاً در چت یا مخزن عمومی منتشر شده‌اند، آن‌ها را تعویض کن.
- مهاجرت‌های دیتابیس با Alembic اجرا می‌شوند؛ در صورت شکست migration، برنامه عمداً متوقف می‌شود تا با دیتابیس ناقص بالا نیاید.
- ربات از Telegram Stars با واحد `XTR` استفاده می‌کند.
- اجرای محلی: `python -m app.main`

## اجرای تست‌ها

```bash
pip install -r requirements.txt
pytest -q
```
