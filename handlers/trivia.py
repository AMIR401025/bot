"""پرسش‌های تیمی با ثبت پاسخ توسط گرداننده و وزن‌دهی به سطح‌ها."""
import json
import random
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
from handlers.menu import edit_safely, back_keyboard
from handlers.team_game import LEVELS, LABELS, POINTS, new_game, scoreboard, next_turn, get_game, save


def load_questions(path):
    with path.open(encoding='utf-8') as f:
        raw = json.load(f)
    data = raw.get('questions') if isinstance(raw, dict) else None
    if not isinstance(data, list) or not data:
        raise ValueError('داده سوالات عمومی نامعتبر است.')
    result = {}
    for q in data:
        if not isinstance(q, dict): raise ValueError('سوال نامعتبر است.')
        ident, opts = q.get('id'), [q.get('correct')] + q.get('wrong', [])
        if type(ident) is not int or ident <= 0 or ident in result or len(opts) != 4 or not all(isinstance(o, str) and 0 < len(o) <= 100 for o in opts) or len(set(opts)) != 4 or q.get('level') not in LEVELS or not all(isinstance(q.get(k), str) and q[k] for k in ('q','explain')):
            raise ValueError('ساختار سوال عمومی نامعتبر است.')
        result[ident] = q
    if set(q['level'] for q in result.values()) != set(LEVELS):
        raise ValueError('هر سه سطح سوال باید موجود باشند.')
    return result

def cb(action, g, param='0'):
    return f"trivia:{action}:{g['token']},{param}"

def setup_keyboard(g):
    return K([[B('👥 جمعی', callback_data=cb('teams', g, '1'))],
              [B(f'{n} تیم', callback_data=cb('teams', g, str(n))) for n in (2,3,4)],
              [B(f'{n} تیم', callback_data=cb('teams', g, str(n))) for n in (5,6)],
              [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def question_keyboard(g, q):
    opts = [q['correct']] + q['wrong']
    order = list(range(4)); random.shuffle(order)
    return K([[B(opts[i], callback_data=cb('answer', g, f"{g['round']}.{q['id']}.{i}"))] for i in order] + [[B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def result_keyboard(g):
    return K([[B('🎲 سوال بعدی', callback_data=cb('next',g))], [B('🔄 بازی جدید', callback_data=cb('new',g))], [B('🏠 بازگشت به منو', callback_data='menu:home:0')]])

def select_question(g, questions, seen=()):
    available = [q for q in questions.values() if q['id'] not in g['used']]
    if not available: return None
    available = [q for q in available if q['id'] not in seen] or available
    groups = {lev: [q for q in available if q['level'] == lev] for lev in LEVELS}
    nonempty = [lev for lev in LEVELS if groups[lev]]
    weight = {'easy': 10, 'medium': 55, 'hard': 35}
    lev = random.choices(nonempty, weights=[weight[x] for x in nonempty], k=1)[0]
    return random.choice(groups[lev])

async def ask_next(query, context, chat_id, state, g):
    questions = context.bot_data['trivia_questions']
    seen = state.setdefault('trivia_seen', [])
    if len(set(seen) & set(questions)) >= len(questions):
        seen.clear()
    q = select_question(g, questions, seen)
    if q is None:
        g['phase'] = 'finished'; save(context, chat_id, state)
        await edit_safely(query, '🏁 همه سوال‌ها استفاده شدند. برای دور تازه بازی جدید را بزنید.\n\n' + scoreboard(g), result_keyboard(g)); return
    g['round'] += 1; g['question_id'] = q['id']; g['used'].append(q['id']); g['phase'] = 'question'
    if q['id'] not in seen: seen.append(q['id'])
    save(context, chat_id, state)
    await edit_safely(query, f"🧠 سوال {LABELS[q['level']]} ({POINTS[q['level']]} امتیاز)\n{scoreboard(g)}\n\n{q['q']}\n\nگرداننده گزینه انتخابی تیم را ثبت کند.", question_keyboard(g,q))

async def open_page(query, context, chat_id, user_id):
    state, g = get_game(context, chat_id, 'trivia')
    if g and g['owner'] != user_id:
        await edit_safely(query, '🔒 یک بازی سوال عمومی فعال است؛ فقط گرداننده آن را مدیریت می‌کند.', back_keyboard()); return
    state = state or {}
    if not g:
        g = new_game(user_id); g.update(used=[], question_id=None)
        state['trivia'] = g
    save(context, chat_id, state)
    if g['phase'] == 'setup':
        await edit_safely(query, '🧠 سوالات عمومی\nجمعی بازی می‌کنید یا چند تیم هستید؟\nگرداننده پاسخ هر تیم را ثبت می‌کند.', setup_keyboard(g))
    elif g['phase'] == 'question':
        q = context.bot_data['trivia_questions'][g['question_id']]
        await edit_safely(query, f"🧠 سوال {LABELS[q['level']]} ({POINTS[q['level']]} امتیاز)\n{scoreboard(g)}\n\n{q['q']}\n\nگرداننده گزینه انتخابی تیم را ثبت کند.", question_keyboard(g,q))
    else:
        await edit_safely(query, '🧠 ادامه بازی\n\n' + scoreboard(g), result_keyboard(g))

async def callback(query, context, chat_id, user_id, action, param):
    state, g = get_game(context, chat_id, 'trivia')
    try: token, arg = param.split(',', 1)
    except ValueError: token, arg = '', ''
    if g and g['owner'] != user_id:
        return
    if not g or token != g['token']:
        await edit_safely(query, '⚠️ بازی منقضی شده یا این دکمه قدیمی است؛ از منو شروع کنید.', back_keyboard()); return
    if action == 'new':
        state.pop('trivia'); save(context, chat_id, state)
        await open_page(query, context, chat_id, user_id); return
    if action == 'teams' and g['phase'] == 'setup' and arg in ('1','2','3','4','5','6'):
        g['scores'] = [0] * int(arg)
        await ask_next(query, context, chat_id, state, g); return
    if action == 'next' and g['phase'] == 'result':
        await ask_next(query, context, chat_id, state, g); return
    if action == 'answer' and g['phase'] == 'question':
        try:
            r, ident, selected = map(int, arg.split('.'))
            if r != g['round'] or ident != g['question_id'] or selected not in range(4): return
            q = context.bot_data['trivia_questions'][ident]
        except (ValueError, KeyError): return
        points = POINTS[q['level']] if selected == 0 else 0
        g['scores'][g['turn']] += points; g['phase'] = 'result'; next_turn(g)
        save(context, chat_id, state)
        await edit_safely(query, f"🧠 {q['q']}\n\n{'✅ درست' if points else '❌ نادرست'} | {points} امتیاز\nپاسخ درست: {q['correct']}\n💡 {q['explain']}\n\n{scoreboard(g)}", result_keyboard(g))
