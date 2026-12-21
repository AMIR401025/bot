"""تنظیمات بسته هاست: متغیر محرمانه پنل، با امکان اجرای محلی از .env."""
import os
from pathlib import Path
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent

def load_token() -> str:
    token = (os.environ.get('BOT_TOKEN') or '').strip()
    if not token:
        token = (dotenv_values(BASE_DIR / '.env').get('BOT_TOKEN') or '').strip()
    if not token or token == 'YOUR_BOT_TOKEN_HERE':
        raise RuntimeError('توکن را به‌صورت Secret با نام BOT_TOKEN در پنل یا در فایل .env وارد کنید.')
    return token

def load_proxy() -> str | None:
    proxy = (os.environ.get('PROXY_URL') or '').strip()
    if not proxy:
        proxy = (dotenv_values(BASE_DIR / '.env').get('PROXY_URL') or '').strip()
    return proxy or None
