# اجرای پایدار روی سرور لینوکس

این راهنما برای Ubuntu/Debian دارای دسترسی sudo است. نمونه `yalda.service` مسیر و کاربر مشخصی دارد؛ برای سرویس‌های PaaS یا ویندوز باید روش دیگری انتخاب شود. بات همچنان از polling استفاده می‌کند، به دامنه، پورت ورودی و webhook نیاز ندارد. سرور باید اینترنت خروجی HTTPS به تلگرام داشته باشد. فقط یک نمونه بات با هر توکن اجرا کنید؛ نسخه شخصی را پیش از اجرا روی سرور متوقف کنید.

## ۱. آماده‌سازی سرور

سیستم، بسته‌های امنیتی و فایروال SSH را مطابق راهنمای ارائه‌دهنده تنظیم کنید. از کلید SSH استفاده کنید و دسترسی sudo را برای خود نگه دارید. قبل از خرید، اتصال خروجی سرور به `api.telegram.org`، هزینه واقعی، محدودیت ترافیک و نسخه Python را بررسی کنید. اینترنت آزاد، دسترسی دائمی و Python 3.11 یا جدیدتر لازم است. در صورت قطعی تلگرام، VPN یا `PROXY_URL` اختیاری در فایل `.env` را روی خود سرور پیکربندی کنید. `127.0.0.1` به خود سرور اشاره دارد.

در سرور:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip curl
python3 --version
curl -I --max-time 15 https://api.telegram.org/
```

کد پاسخ HTTP الزاماً ۲۰۰ نیست؛ دریافت پاسخ HTTPS نشان‌دهنده دسترسی شبکه است، ولی کافی برای اثبات معتبر بودن توکن یا سلامت طولانی‌مدت شبکه نیست. خطای DNS، TLS یا timeout باید در شبکه بررسی شود.

## ۲. انتقال پروژه

روی سرور حساب سیستمی بدون ورود تعاملی و پوشه بسازید:

```bash
sudo useradd --system --user-group --home-dir /opt/yalda --shell /usr/sbin/nologin yalda
sudo mkdir -p /opt/yalda/bot
sudo chown -R yalda:yalda /opt/yalda
```

اگر حساب `yalda` از قبل وجود دارد، به جای اجرای دوباره useradd کاربر موجود و مالکیت مسیر را بررسی کنید. پروژه را با روش امن دلخواه خود منتقل کنید. مثلاً با نصب rsync روی هر دو سیستم، در ترمینال **کامپیوتر شخصی** و در پوشه والد `bot`:

```bash
# USER و SERVER_IP را با نام حساب SSH و نشانی سرور جایگزین کنید.
# با rsync از ارسال توکن، محیط مجازی و لاگ جلوگیری می‌شود.
rsync -av --exclude='.env' --exclude='.venv' --exclude='bot.log*' --exclude='state.db*' --exclude='backups' --exclude='__pycache__' bot/ USER@SERVER_IP:~/yalda-upload/
```

سپس در **سرور** (ابتدا درستی محتویات `~/yalda-upload` را بررسی کنید):

```bash
sudo cp -a ~/yalda-upload/. /opt/yalda/bot/
sudo chown -R yalda:yalda /opt/yalda/bot
sudo -u yalda python3 -m venv /opt/yalda/bot/.venv
sudo -u yalda /opt/yalda/bot/.venv/bin/python -m pip install -r /opt/yalda/bot/requirements.txt
```

بهتر است پوشه مجازی `.venv` محلی و `bot.log` را منتقل نکنید. روی سرور یک venv تازه ساخته می‌شود. مطمئن شوید توکن را فقط از طریق کانال امن انتقال می‌دهید؛ در صورت امکان `.env` را محلی منتقل نکنید و روی سرور به‌صورت زیر بسازید. هرگز توکن را در دستور shell، مخزن عمومی، اسکرین‌شات یا گفتگو ننویسید.

```bash
sudo install -m 600 -o yalda -g yalda /dev/null /opt/yalda/bot/.env
sudo nano /opt/yalda/bot/.env
```

داخل ویرایشگر، خط `BOT_TOKEN=...` را با مقدار واقعی بنویسید، ذخیره کنید و ببندید. کاربر yalda باید بتواند پوشه پروژه را بنویسد تا `bot.log` ثبت شود. دستور `install` فایل مقصد را خالی می‌کند؛ اگر قبلاً `.env` معتبری روی سرور دارید آن را دوباره اجرا نکنید.

## ۳. تست دستی و راه‌اندازی systemd

ابتدا نسخه محلی را متوقف کنید؛ روی سرور تست دستی انجام دهید:

```bash
cd /opt/yalda/bot
sudo -u yalda .venv/bin/python main.py
```

در تلگرام `/start` و چند دکمه را امتحان کنید، سپس با Ctrl+C متوقف کنید. حالا سرویس را نصب کنید:

```bash
sudo cp /opt/yalda/bot/deploy/yalda.service /etc/systemd/system/yalda.service
sudo systemctl daemon-reload
sudo systemctl enable --now yalda.service
sudo systemctl status yalda.service --no-pager
```

مدیریت سرویس:

```bash
sudo systemctl restart yalda.service
sudo systemctl stop yalda.service
sudo journalctl -u yalda.service -n 100 --no-pager
sudo journalctl -u yalda.service -f
```

قبل از اشتراک هر لاگ، توکن، نشانی URL حاوی توکن، شناسه‌ها و اطلاعات شخصی را حذف کنید. در صورت خرابی سرویس، systemd پس از ۱۰ ثانیه دوباره آن را اجرا می‌کند؛ این کار علت خطا را رفع نمی‌کند. وضعیت بازی‌ها در `state.db` ذخیره می‌شود و پس از راه‌اندازی مجدد تا انقضای دو ساعت بی‌کاری بازگردانده می‌شود. این پایگاه داده نقش‌های محرمانه مافیا را در خود دارد و نباید منتشر شود. لاگ برنامه هم در `/opt/yalda/bot/bot.log` نگهداری و به اندازه محدود چرخانده می‌شود.

برای به‌روزرسانی، سرویس را متوقف کنید، کد و داده جدید را بدون جایگزین‌کردن `.env` منتقل کنید، وابستگی‌ها را در صورت تغییر نصب کنید و سرویس را دوباره روشن کنید. بکاپ امن از کد و داده‌ها داشته باشید؛ `.env` را جداگانه و محرمانه نگه دارید.

### فایل سرویس جایگزین مطابق الگوی قابل تنظیم

`deploy/yalda-bot.service` الگوی جایگزینی با `Restart=always` است. پیش از نصب، `YOUR_USER` و مسیرهای `/opt/yalda/bot` را با مقادیر واقعی ویرایش کنید. آن را به `/etc/systemd/system/yalda-bot.service` کپی و با `sudo systemctl daemon-reload` و `sudo systemctl enable --now yalda-bot` راه‌اندازی کنید؛ برای لاگ از `journalctl -u yalda-bot -f` استفاده کنید. **هم‌زمان با `yalda.service` فعال نکنید** تا دو نسخه polling اجرا نشوند. کاربر سرویس باید به دایرکتوری و `state.db` و `bot.log` دسترسی نوشتن داشته باشد. `Restart=always` قفل شدن بی‌پایان را تشخیص نمی‌دهد و مشکل شبکه را به‌تنهایی رفع نمی‌کند. این فایل صرفاً الگو است و نصب سرویس روی سرور شما جداگانه لازم است.
