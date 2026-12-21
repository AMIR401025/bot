"""اجرای ربات با polling؛ نیازی به وب‌هوک نیست."""
import logging
import re
from logging.handlers import RotatingFileHandler
from telegram.ext import AIORateLimiter, Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters
from config import BASE_DIR, load_proxy, load_token
from handlers.menu import (start, menu_command, help_command, callback_router, keyboard_action,
                           START_BUTTON, MENU_BUTTON, HELP_BUTTON)
from handlers.hafez import load_poems
from handlers.pantomime import load_words
from handlers.trivia import load_questions
from handlers.mafia import receive_names
from utils.state import StateStore
from utils.rate_limit import RateLimiter
from utils.processor import PerChatProcessor
from handlers.admin import end_game

logger = logging.getLogger(__name__)

def setup_logging():
    logging.basicConfig(
        format='%(asctime)s %(levelname)s %(name)s: %(message)s', level=logging.INFO,
        handlers=[logging.StreamHandler(), RotatingFileHandler(BASE_DIR / 'bot.log', maxBytes=1_000_000, backupCount=3, encoding='utf-8')],
    )
    # نشانی درخواست‌های تلگرام می‌تواند حاوی توکن باشد.
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)

async def cleanup(context):
    context.bot_data['states'].cleanup()
    context.bot_data['rate_limiter'].cleanup()

async def error_handler(update, context):
    logger.error('خطا هنگام پردازش به‌روزرسانی', exc_info=context.error)

async def close_states(app):
    app.bot_data['states'].close()

def build_application(token, proxy=None, db_path=None):
    builder = (Application.builder().token(token)
               .concurrent_updates(PerChatProcessor())
               .rate_limiter(AIORateLimiter(group_max_rate=0, max_retries=1))
               .connect_timeout(10).read_timeout(20).write_timeout(20).pool_timeout(10)
               .get_updates_read_timeout(20)
               .post_shutdown(close_states))
    if proxy:
        builder = builder.proxy(proxy).get_updates_proxy(proxy)
    app = builder.build()
    app.bot_data['poems'] = load_poems(BASE_DIR / 'data' / 'hafez.json')
    app.bot_data['pantomime_words'] = load_words(BASE_DIR / 'data' / 'pantomime.json')
    app.bot_data['trivia_questions'] = load_questions(BASE_DIR / 'data' / 'trivia.json')
    app.bot_data['states'] = StateStore(path=db_path)
    app.bot_data['rate_limiter'] = RateLimiter()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('menu', menu_command))
    app.add_handler(CommandHandler('help', help_command))
    app.add_handler(CommandHandler('endgame', end_game))
    app.add_handler(CallbackQueryHandler(callback_router))
    keyboard_pattern = '^(?:' + '|'.join(map(re.escape, (START_BUTTON, MENU_BUTTON, HELP_BUTTON))) + ')$'
    app.add_handler(MessageHandler(filters.TEXT & filters.Regex(keyboard_pattern), keyboard_action))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_names))
    app.add_error_handler(error_handler)
    app.job_queue.run_repeating(cleanup, interval=300, first=300)
    return app

def main():
    setup_logging()
    try:
        token = load_token()
    except RuntimeError as exc:
        logger.error('%s', exc)
        return
    logger.info('ربات در حال اجرا با polling است.')
    app = build_application(token, proxy=load_proxy(), db_path=BASE_DIR / 'state.db')
    app.run_polling(
        bootstrap_retries=-1,
        drop_pending_updates=True,
        allowed_updates=['message', 'callback_query'],
    )

if __name__ == '__main__':
    main()
