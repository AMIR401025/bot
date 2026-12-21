"""انتخاب حروف فارسی بدون تکرار در یک دور."""
import random
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from handlers.menu import edit_safely, back_keyboard

LETTERS = tuple('ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی')
HARD = frozenset('ثذژصضطظعغ')

def new_game():
    return {'used': [], 'exclude_hard': False, 'current': None}

def draw_letter(game, rng=random):
    available = [x for x in LETTERS if x not in game['used'] and not (game['exclude_hard'] and x in HARD)]
    if not available:
        game['current'] = None
        return None
    letter = rng.choice(available)
    game['used'].append(letter)
    game['current'] = letter
    return letter

def text(game):
    used = '، '.join(game['used']) or 'هنوز حرفی انتخاب نشده'
    current = f"🎲 حرف فعلی: {game['current']}" if game['current'] else '🎲 دکمه «حرف بعدی» را بزن.'
    return f'🔤 اسم‌فامیل\n\n{current}\n\n📝 حروف استفاده‌شده: {used}'

def keyboard(game):
    check = '✅' if game['exclude_hard'] else '⬜️'
    return InlineKeyboardMarkup([
        [InlineKeyboardButton('🎲 حرف بعدی', callback_data='esmfamil:next:0')],
        [InlineKeyboardButton(f'{check} حذف حروف سخت', callback_data='esmfamil:toggle:0')],
        [InlineKeyboardButton('🔄 شروع دور جدید', callback_data='esmfamil:reset:0')],
        [InlineKeyboardButton('🏠 بازگشت به منو', callback_data='menu:home:0')],
    ])

async def open_page(query, context, chat_id):
    store = context.bot_data['states']
    state = store.get(chat_id) or {}
    game = state.setdefault('esmfamil', new_game())
    store.set(chat_id, state)
    await edit_safely(query, text(game), keyboard(game))

async def callback(query, context, chat_id, action, param):
    store = context.bot_data['states']
    state = store.get(chat_id)
    if state is None or 'esmfamil' not in state or param != '0' or action not in ('next', 'toggle', 'reset'):
        await edit_safely(query, '⚠️ این بازی منقضی شده است؛ دوباره از منو شروع کن.', back_keyboard())
        return
    game = state['esmfamil']
    note = ''
    if action == 'next':
        if draw_letter(game) is None:
            note = '\n\n🏁 حروف مجاز تمام شدند؛ دور جدید شروع کن یا تنظیم حروف سخت را تغییر بده.'
    elif action == 'toggle':
        game['exclude_hard'] = not game['exclude_hard']
    else:
        exclude = game['exclude_hard']
        game = state['esmfamil'] = new_game()
        game['exclude_hard'] = exclude
    store.set(chat_id, state)
    await edit_safely(query, text(game) + note, keyboard(game))
