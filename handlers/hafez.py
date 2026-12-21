"""فال حافظ با استفاده از داده محلی و قرعه‌کشی بدون تکرار در هر دور."""
import json
import random
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from handlers.menu import edit_safely, back_keyboard


def load_poems(path):
    with path.open(encoding='utf-8') as source:
        poems = json.load(source)
    if not isinstance(poems, list) or len(poems) < 2:
        raise ValueError('فایل داده حافظ باید دست‌کم دو غزل داشته باشد.')
    ids = set()
    for p in poems:
        if not isinstance(p, dict) or not isinstance(p.get('id'), int) or p['id'] in ids or not isinstance(p.get('title'), str) or not isinstance(p.get('beyts'), list) or len(p['beyts']) < 4:
            raise ValueError('ساختار یا شناسه غزل حافظ نامعتبر است.')
        if any(not isinstance(b, list) or len(b) != 2 or not all(isinstance(s, str) and s for s in b) for b in p['beyts']):
            raise ValueError('ساختار ابیات حافظ نامعتبر است.')
        if not isinstance(p.get('interpretation'), str) or not p['interpretation'].strip():
            raise ValueError('تعبیر غزل حافظ موجود نیست.')
        ids.add(p['id'])
    return poems


def draw_poem(state, poems, rng=random):
    deck = state.get('deck', [])
    if not deck:
        deck = list(range(len(poems)))
        rng.shuffle(deck)
        if len(deck) > 1 and deck[-1] == state.get('last'):
            deck[-1], deck[0] = deck[0], deck[-1]
    idx = deck.pop()
    state.update(deck=deck, last=idx)
    return poems[idx]


def render_poem(poem):
    interpretation = poem['interpretation'].strip()
    # جا برای تعبیر حفظ می‌شود و طول تلگرام بر مبنای واحدهای UTF-16 کنترل می‌شود.
    def units(text):
        return len(text.encode('utf-16-le')) // 2
    suffix = '\n\n🔮 تعبیر فال:\n' + interpretation
    text = '📖 ' + poem['title'] + '\n\n'
    for first, second in poem['beyts'][:6]:
        verse = first + '\n' + second + '\n\n'
        if units(text + verse + suffix) > 4096:
            break
        text += verse
    return text.rstrip() + suffix



def keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton('🔮 فال دوباره', callback_data='hafez:draw:0')],
        [InlineKeyboardButton('🏠 بازگشت به منو', callback_data='menu:home:0')],
    ])

async def open_page(query, context, chat_id):
    store = context.bot_data['states']
    state = store.get(chat_id) or {}
    state['hafez'] = state.get('hafez', {})
    store.set(chat_id, state)
    await edit_safely(query, '🔮 نیت کن و با دلی آرام دکمه فال را بزن...\n\n📖 حافظ منتظر توست.', keyboard())

async def callback(query, context, chat_id, action, param):
    store = context.bot_data['states']
    state = store.get(chat_id)
    if action != 'draw' or param != '0' or state is None or 'hafez' not in state:
        await edit_safely(query, '⚠️ این فال منقضی شده است؛ دوباره از منو شروع کن.', back_keyboard())
        return
    poem = draw_poem(state['hafez'], context.bot_data['poems'])
    store.set(chat_id, state)
    await edit_safely(query, render_poem(poem), keyboard())
