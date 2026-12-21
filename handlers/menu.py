from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

SECTIONS = {
    'hafez': '📖 فال حافظ',
    'esmfamil': '🔤 اسم‌فامیل',
    'pantomime': '🎭 پانتومیم',
    'trivia': '🧠 سوالات عمومی',
    'mafia': '🕵️ مافیا',
}
WELCOME = '🍉 به ربات یلدا خوش اومدی!\nیکی از بخش‌ها رو انتخاب کن:'
START_BUTTON = '🚀 شروع'
MENU_BUTTON = '🏠 منوی اصلی'
HELP_BUTTON = '❓ راهنما'

def reply_keyboard():
    return ReplyKeyboardMarkup([[START_BUTTON, MENU_BUTTON, HELP_BUTTON]], resize_keyboard=True, is_persistent=True)

def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(SECTIONS['hafez'], callback_data='menu:open:hafez'),
         InlineKeyboardButton(SECTIONS['esmfamil'], callback_data='menu:open:esmfamil')],
        [InlineKeyboardButton(SECTIONS['pantomime'], callback_data='menu:open:pantomime'),
         InlineKeyboardButton(SECTIONS['trivia'], callback_data='menu:open:trivia')],
        [InlineKeyboardButton(SECTIONS['mafia'], callback_data='menu:open:mafia')],
    ])

def back_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton('🏠 بازگشت به منو', callback_data='menu:home:0')]])

async def edit_safely(query, text, reply_markup):
    try:
        await query.edit_message_text(text=text, reply_markup=reply_markup)
    except BadRequest as exc:
        if 'message is not modified' not in str(exc).lower():
            raise

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # تلگرام اجازه ارسال کیبورد معمولی و شیشه‌ای در یک پیام را نمی‌دهد.
    await update.effective_message.reply_text('🍉 دکمه‌های دسترسی سریع آماده‌اند.', reply_markup=reply_keyboard())
    await update.effective_message.reply_text(WELCOME, reply_markup=main_keyboard())

async def menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(WELCOME, reply_markup=main_keyboard())

async def keyboard_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.effective_message.text
    if text == START_BUTTON:
        await start(update, context)
    elif text == MENU_BUTTON:
        await menu_command(update, context)
    elif text == HELP_BUTTON:
        await help_command(update, context)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        '🍉 با /menu منو را باز کن و با دکمه‌ها بین بخش‌ها جابه‌جا شو.\n'
        'فال حافظ، اسم‌فامیل، پانتومیم، سوالات عمومی و مافیا آماده‌اند. وضعیت بازی تا دو ساعت بی‌کاری و پس از راه‌اندازی مجدد حفظ می‌شود. برای پایان بازی از /endgame استفاده کن.',
        reply_markup=back_keyboard())

async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        await _callback_router(update, context)
    except BadRequest as exc:
        if 'query is too old' not in str(exc).lower():
            raise

async def _callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    # پانتومیم برای نمایش محرمانه باید تنها پاسخ callback را با alert بدهد.
    user = update.effective_user
    data = query.data or ''
    parts = data.split(':')
    allowed = bool(user) and context.bot_data['rate_limiter'].allow(user.id)
    chat = update.effective_chat
    if allowed and chat and len(parts) == 3 and parts[0] == 'pantomime' and parts[1] == 'word':
        from handlers import pantomime
        await pantomime.answer_word(query, context, chat.id, user.id, parts[2])
        return
    if allowed and chat and len(parts) == 3 and parts[0] == 'mafia' and parts[1] == 'reveal':
        from handlers import mafia
        await mafia.reveal(query, context, chat.id, user.id, parts[2])
        return
    # همه کنترل‌های تیمی به‌جز نمایش خصوصی کلمه متعلق به گرداننده‌اند.
    protected = None
    if chat and len(parts) == 3:
        if parts[0] in ('pantomime', 'trivia', 'mafia'):
            protected = parts[0]
        elif parts[0] == 'menu' and parts[1] == 'open' and parts[2] in ('pantomime', 'trivia', 'mafia'):
            protected = parts[2]
    if allowed and protected:
        state = context.bot_data['states'].get(chat.id)
        game = state.get(protected) if state else None
        if game and game['owner'] != user.id:
            await query.answer('فقط گرداننده می‌تواند این بازی را مدیریت کند.', show_alert=True)
            return
    if not allowed:
        await query.answer('⏳ کمی آهسته‌تر؛ لطفاً دوباره تلاش کن.', cache_time=0)
        return
    await query.answer()
    if len(parts) != 3:
        await edit_safely(query, '⚠️ این دکمه معتبر نیست یا بازی منقضی شده است. دوباره از منو شروع کن.', back_keyboard())
        return
    section, action, param = parts
    chat = update.effective_chat
    if not chat:
        return
    if section in ('hafez', 'esmfamil', 'pantomime', 'trivia', 'mafia'):
        from handlers import hafez, esmfamil, pantomime, trivia, mafia
        module = {'hafez': hafez, 'esmfamil': esmfamil, 'pantomime': pantomime, 'trivia': trivia, 'mafia': mafia}[section]
        if section in ('pantomime', 'trivia', 'mafia'):
            await module.callback(query, context, chat.id, user.id, action, param)
        else:
            await module.callback(query, context, chat.id, action, param)
        return
    if section != 'menu':
        await edit_safely(query, '⚠️ این دکمه معتبر نیست یا بازی منقضی شده است. دوباره از منو شروع کن.', back_keyboard())
        return
    if action == 'home' and param == '0':
        await edit_safely(query, WELCOME, main_keyboard())
    elif action == 'open' and param in ('hafez', 'esmfamil', 'pantomime', 'trivia', 'mafia'):
        from handlers import hafez, esmfamil, pantomime, trivia, mafia
        module = {'hafez': hafez, 'esmfamil': esmfamil, 'pantomime': pantomime, 'trivia': trivia, 'mafia': mafia}[param]
        if param in ('pantomime', 'trivia', 'mafia'):
            await module.open_page(query, context, chat.id, user.id)
        else:
            await module.open_page(query, context, chat.id)
    elif action == 'open' and param in SECTIONS:
        await edit_safely(query, f'{SECTIONS[param]}\n\n🚧 این بخش در فازهای بعدی آماده می‌شود.', back_keyboard())
    else:
        await edit_safely(query, '⚠️ این دکمه معتبر نیست یا بازی منقضی شده است. دوباره از منو شروع کن.', back_keyboard())
