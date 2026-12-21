"""پانتومیم تیمی؛ کلمات صرفاً در پاسخ محرمانه callback ارسال می‌شوند."""
import json
import random
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
from handlers.menu import edit_safely, back_keyboard
from handlers.team_game import LEVELS, LABELS, POINTS, new_game, scoreboard, next_turn, get_game, save


def load_words(path):
    with path.open(encoding='utf-8') as f:
        obj = json.load(f)
    data = obj.get('categories') if isinstance(obj, dict) else None
    if not isinstance(data, dict) or not data:
        raise ValueError('دسته‌بندی پانتومیم نامعتبر است.')
    for key, cat in data.items():
        if not isinstance(key, str) or not key.isascii() or not key.isalnum() or len(key) > 12 or not isinstance(cat, dict) or not isinstance(cat.get('title'), str):
            raise ValueError('نام دسته پانتومیم نامعتبر است.')
        for lev in LEVELS:
            words = cat.get(lev)
            if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip() and len(w.encode('utf-16-le')) // 2 <= 120 for w in words) or len(set(words)) != len(words):
                raise ValueError('فهرست کلمات پانتومیم نامعتبر است.')
    return data

def cb(action, game, param='0'):
    return f"pantomime:{action}:{game['token']},{param}"

def setup_keyboard(g):
    return K([[B('👥 جمعی', callback_data=cb('teams', g, '1'))],
              [B(f'{n} تیم', callback_data=cb('teams', g, str(n))) for n in (2, 3, 4)],
              [B(f'{n} تیم', callback_data=cb('teams', g, str(n))) for n in (5, 6)],
              [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def categories_keyboard(g, words):
    return K([[B(v['title'], callback_data=cb('cat', g, k))] for k,v in words.items()] + [
        [B('🔄 بازی جدید', callback_data=cb('new', g))],
        [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def level_keyboard(g, category):
    opened = category not in g['locked_easy']
    rows = [[B(('🔒 ' if lev == 'easy' and not opened else '') + LABELS[lev] + f' ({POINTS[lev]} امتیاز)', callback_data=cb('level', g, lev))] for lev in LEVELS]
    return K(rows + [[B('📂 تغییر دسته', callback_data=cb('categories', g))], [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def round_keyboard(g):
    r = str(g['round'])
    return K([[B('🙈 نمایش کلمه برای اجراکننده', callback_data=cb('word', g, r))],
              [B('✅ درست', callback_data=cb('judge', g, r + '.yes')), B('❌ نادرست', callback_data=cb('judge', g, r + '.no'))],
              [B('🔄 بازی جدید', callback_data=cb('new', g))],
              [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def after_keyboard(g):
    return K([[B('🎭 نوبت بعدی', callback_data=cb('categories', g))], [B('🔄 بازی جدید', callback_data=cb('new', g))], [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

async def open_page(query, context, chat_id, user_id):
    store = context.bot_data['states']
    state, g = get_game(context, chat_id, 'pantomime')
    if g and g['owner'] != user_id:
        await edit_safely(query, '🔒 یک بازی پانتومیم در این گفتگو فعال است؛ فقط گرداننده می‌تواند آن را مدیریت کند.', back_keyboard())
        return
    state = state or {}
    if not g:
        g = new_game(user_id); g.update(used={}, locked_easy=[], category=None, pending=None)
        state['pantomime'] = g
    if g['phase'] not in ('setup', 'pending'):
        g['phase'] = 'category'
    save(context, chat_id, state)
    if g['phase'] == 'setup':
        await edit_safely(query, '🎭 پانتومیم\nجمعی بازی می‌کنید یا چند تیم هستید؟\nگرداننده نتیجه‌ها را ثبت می‌کند.', setup_keyboard(g))
    elif g['phase'] == 'pending':
        await edit_safely(query, f"🎭 {scoreboard(g)}\nسطح: {LABELS[g['level']]}\n\nاجراکننده کلمه را ببیند؛ سپس گرداننده داوری کند.", round_keyboard(g))
    else:
        await edit_safely(query, '🎭 دسته را انتخاب کنید.\n\n' + scoreboard(g), categories_keyboard(g, context.bot_data['pantomime_words']))

async def callback(query, context, chat_id, user_id, action, param):
    state, g = get_game(context, chat_id, 'pantomime')
    try: token, arg = param.split(',', 1)
    except ValueError: token, arg = '', ''
    if g and g['owner'] != user_id:
        return
    if not g or token != g['token']:
        await edit_safely(query, '⚠️ بازی منقضی شده یا این دکمه قدیمی است؛ از منو شروع کنید.', back_keyboard()); return
    words = context.bot_data['pantomime_words']
    if action == 'new':
        state.pop('pantomime'); save(context, chat_id, state)
        await open_page(query, context, chat_id, user_id); return
    if action == 'teams' and g['phase'] == 'setup' and arg in ('1','2','3','4','5','6'):
        g['scores'] = [0] * int(arg); g['phase'] = 'category'
        save(context, chat_id, state)
        await edit_safely(query, '🎭 دسته را انتخاب کنید.\n\n' + scoreboard(g), categories_keyboard(g, words)); return
    if action == 'categories' and g['phase'] in ('category', 'level', 'result'):
        g['phase'] = 'category'; save(context, chat_id, state)
        await edit_safely(query, '🎭 دسته را انتخاب کنید.\n\n' + scoreboard(g), categories_keyboard(g, words)); return
    if action == 'cat' and g['phase'] in ('category','level') and arg in words:
        g['category'] = arg; g['phase'] = 'level'; save(context, chat_id, state)
        await edit_safely(query, f"🎭 {words[arg]['title']}\n{scoreboard(g)}\n\nپس از استفاده از یک کلمه آسان، آسان همین دسته تا داوری یک کلمه سخت قفل می‌شود.", level_keyboard(g, arg)); return
    if action == 'level' and g['phase'] == 'level' and arg in LEVELS:
        cat = g['category']
        if arg == 'easy' and cat in g['locked_easy']:
            await edit_safely(query, f"🔒 ابتدا یک کلمه سخت از {words[cat]['title']} بازی و داوری کنید.\n\n{scoreboard(g)}", level_keyboard(g, cat)); return
        used = g['used'].setdefault(cat, [])
        choices = [w for w in words[cat][arg] if w not in used]
        if not choices:
            await edit_safely(query, f'🏁 کلمات استفاده‌نشده این سطح تمام شده‌اند. سطح یا دسته دیگری انتخاب کنید.\n\n{scoreboard(g)}', level_keyboard(g, cat)); return
        word = random.choice(choices); used.append(word)
        g['round'] += 1; g['level'] = arg; g['pending'] = {'word': word, 'viewer': None}; g['phase'] = 'pending'
        save(context, chat_id, state)
        await edit_safely(query, f"🎭 {words[cat]['title']} | {LABELS[arg]}\n{scoreboard(g)}\n\nاجراکننده دکمه نمایش را بزند؛ سپس گرداننده داوری کند.", round_keyboard(g)); return
    if action == 'judge' and g['phase'] == 'pending':
        try: rid, decision = arg.split('.')
        except ValueError: return
        if rid != str(g['round']) or decision not in ('yes', 'no') or g['pending']['viewer'] is None:
            return
        earned = POINTS[g['level']] if decision == 'yes' else 0
        g['scores'][g['turn']] += earned
        if g['level'] == 'easy' and g['category'] not in g['locked_easy']:
            g['locked_easy'].append(g['category'])
        elif g['level'] == 'hard' and g['category'] in g['locked_easy']:
            g['locked_easy'].remove(g['category'])
        word = g['pending']['word']; g['pending'] = None; g['phase'] = 'result'
        next_turn(g); save(context, chat_id, state)
        await edit_safely(query, f"{'✅ درست' if earned else '❌ نادرست'} | {earned} امتیاز\n🎭 کلمه: {word}\n\n{scoreboard(g)}", after_keyboard(g)); return

async def answer_word(query, context, chat_id, user_id, param):
    state, g = get_game(context, chat_id, 'pantomime')
    try: token, rid = param.split(',', 1)
    except ValueError: token, rid = '', ''
    if not g or g['token'] != token or g['phase'] != 'pending' or str(g['round']) != rid:
        await query.answer('بازی یا این دکمه منقضی شده است.', show_alert=True, cache_time=0); return
    pending = g['pending']
    if pending['viewer'] is not None and pending['viewer'] != user_id:
        await query.answer('این کلمه قبلاً به اجراکننده دیگری نمایش داده شده است.', show_alert=True, cache_time=0); return
    await query.answer('🎭 کلمه تو: ' + pending['word'], show_alert=True, cache_time=0)
    pending['viewer'] = user_id; save(context, chat_id, state)
