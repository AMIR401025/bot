"""توزیع محرمانه نقش مافیا برای گرداننده؛ هیچ نقشی در گروه ارسال نمی‌شود."""
import secrets
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
from telegram.error import BadRequest, TelegramError
from handlers.menu import edit_safely, back_keyboard
from handlers.team_game import get_game, save

SPECIALS = {'godfather': 'گادفادر', 'doctor': 'دکتر', 'detective': 'کارآگاه', 'sniper': 'اسنایپر'}

def new_game(owner):
    return {'owner': owner, 'token': secrets.token_hex(3), 'phase': 'count', 'count': 5,
            'mafia': 1, 'specials': {key: False for key in SPECIALS}, 'players': [], 'seen': [], 'prompt_id': None}

def cb(action, game, param='0'):
    return f"mafia:{action}:{game['token']},{param}"

def count_keyboard(g):
    return K([[B('➖', callback_data=cb('count',g,'-1')), B(str(g['count']), callback_data=cb('noop',g)), B('➕', callback_data=cb('count',g,'1'))],
              [B('ادامه ➡️',callback_data=cb('roles',g))], [B('🏠 بازگشت به منو',callback_data='menu:home:0')]])

def roles_keyboard(g):
    rows = [[B('➖',callback_data=cb('mafiacount',g,'-1')), B('مافیای ساده: '+str(g['mafia']),callback_data=cb('noop',g)), B('➕',callback_data=cb('mafiacount',g,'1'))]]
    for key, label in SPECIALS.items():
        rows.append([B(('✅ ' if g['specials'][key] else '⬜️ ') + label, callback_data=cb('toggle',g,key))])
    rows += [[B('📝 ثبت بازیکنان',callback_data=cb('names',g))], [B('↩️ تعداد بازیکنان',callback_data=cb('backcount',g))], [B('🏠 بازگشت به منو',callback_data='menu:home:0')]]
    return K(rows)

def names_keyboard(g):
    return K([[B('👥 استفاده از اسامی پیش‌فرض',callback_data=cb('default',g))], [B('↩️ تغییر نقش‌ها',callback_data=cb('roles',g))], [B('🏠 بازگشت به منو',callback_data='menu:home:0')]])

def players_keyboard(g):
    rows = []
    for i,p in enumerate(g['players']):
        label = ('✅ ' if i in g['seen'] else '👤 ') + p['name']
        rows.append([B(label, callback_data=cb('seen' if i in g['seen'] else 'reveal',g,str(i)))])
    rows += [[B('🔐 ارسال فهرست نقش‌ها به چت خصوصی گرداننده',callback_data=cb('full',g))], [B('🔄 بازی جدید',callback_data=cb('new',g))], [B('🏠 بازگشت به منو',callback_data='menu:home:0')]]
    return K(rows)

def count_text(g):
    return f"🕵️ مافیا\n\nتعداد بازیکنان را تعیین کنید: {g['count']} نفر\nفقط گرداننده این بازی را مدیریت می‌کند."

def roles_text(g, error=''):
    active = sum(g['specials'].values()) + g['mafia']
    cities = max(0, g['count'] - active)
    return f"🕵️ نقش‌های بازی {g['count']} نفره\nنقش‌های انتخاب‌شده: {active} | شهروند: {cities}\n\n{error}تعداد مافیای ساده و نقش‌های اختیاری را تنظیم کنید."

def names_text(g):
    return (f"📝 نام {g['count']} بازیکن را در یک پیام بفرست؛ هر نام یک خط.\n"
            'یا از اسامی پیش‌فرض استفاده کن. در گروه برای دریافت پیام معمولی ممکن است غیرفعال‌کردن Privacy Mode لازم باشد.\n'
            'نام‌ها در همین گفتگو قابل مشاهده‌اند؛ نقش‌ها محرمانه‌اند.')

def players_text(g, note=''):
    remaining = len(g['players']) - len(g['seen'])
    status = f'⏳ {remaining} نفر هنوز نقش خود را ندیده‌اند.' if remaining else '✅ همه نقش‌ها پخش شد.'
    return ('🕵️ پخش نقش‌ها\n' + status + '\n\n'
            'گرداننده دکمه هر بازیکن را بزند و پنجره محرمانه را فقط به او نشان دهد. '
            'هنگام نمایش، نام او ✅ می‌شود.\n' + note)

def assign(g, names):
    roles = ['مافیای ساده'] * g['mafia']
    roles += [label for key,label in SPECIALS.items() if g['specials'][key]]
    if len(roles) > g['count'] or len(names) != g['count']:
        raise ValueError('تعداد نقش‌ها یا بازیکنان نامعتبر است.')
    roles += ['شهروند'] * (g['count'] - len(roles))
    secrets.SystemRandom().shuffle(roles)
    g['players'] = [{'name': name, 'role': role} for name, role in zip(names, roles)]
    g['seen'] = []; g['phase'] = 'reveal'; g['prompt_id'] = None

async def open_page(query, context, chat_id, user_id):
    state, g = get_game(context, chat_id, 'mafia')
    if g and g['owner'] != user_id:
        return
    state = state or {}
    if not g:
        g = new_game(user_id); state['mafia'] = g
    save(context, chat_id, state)
    if g['phase'] == 'count':
        await edit_safely(query, count_text(g), count_keyboard(g))
    elif g['phase'] == 'roles':
        await edit_safely(query, roles_text(g), roles_keyboard(g))
    elif g['phase'] == 'names':
        g['prompt_id'] = query.message.message_id; save(context, chat_id, state)
        await edit_safely(query, names_text(g), names_keyboard(g))
    else:
        await edit_safely(query, players_text(g), players_keyboard(g))

async def callback(query, context, chat_id, user_id, action, param):
    state, g = get_game(context, chat_id, 'mafia')
    try: token, arg = param.split(',',1)
    except ValueError: token, arg = '', ''
    if g and g['owner'] != user_id: return
    if not g or token != g['token']:
        await edit_safely(query, '⚠️ بازی مافیا منقضی شده یا دکمه قدیمی است؛ دوباره شروع کنید.',back_keyboard()); return
    if action == 'new':
        state.pop('mafia'); save(context,chat_id,state)
        await open_page(query,context,chat_id,user_id); return
    if action in ('noop','seen'): return
    if action == 'count' and g['phase'] == 'count' and arg in ('1','-1'):
        g['count'] = max(5,min(25,g['count'] + int(arg))); save(context,chat_id,state)
        await edit_safely(query,count_text(g),count_keyboard(g)); return
    if action == 'backcount' and g['phase'] == 'roles':
        g['phase'] = 'count'; save(context,chat_id,state)
        await edit_safely(query,count_text(g),count_keyboard(g)); return
    if action == 'roles' and g['phase'] in ('count','names'):
        g['phase'] = 'roles'; g['prompt_id'] = None; save(context,chat_id,state)
        await edit_safely(query,roles_text(g),roles_keyboard(g)); return
    if action == 'mafiacount' and g['phase'] == 'roles' and arg in ('1','-1'):
        g['mafia'] = max(0,min(25,g['mafia'] + int(arg))); save(context,chat_id,state)
        await edit_safely(query,roles_text(g),roles_keyboard(g)); return
    if action == 'toggle' and g['phase'] == 'roles' and arg in SPECIALS:
        g['specials'][arg] = not g['specials'][arg]; save(context,chat_id,state)
        await edit_safely(query,roles_text(g),roles_keyboard(g)); return
    if action == 'names' and g['phase'] == 'roles':
        if g['mafia'] + sum(g['specials'].values()) > g['count']:
            await edit_safely(query,roles_text(g,'⚠️ مجموع نقش‌ها بیش از تعداد بازیکنان است.\n\n'),roles_keyboard(g)); return
        g['phase'] = 'names'; g['prompt_id'] = query.message.message_id; save(context,chat_id,state)
        await edit_safely(query,names_text(g),names_keyboard(g)); return
    if action == 'default' and g['phase'] == 'names':
        assign(g,[f'بازیکن {i}' for i in range(1,g['count'] + 1)]); save(context,chat_id,state)
        await edit_safely(query,players_text(g),players_keyboard(g)); return
    if action == 'full' and g['phase'] == 'reveal':
        # ارسال صرفاً به شناسه خصوصی گرداننده، هرگز به چت گروه.
        text = '🔐 فهرست محرمانه نقش‌ها\n\n' + '\n'.join(f"{p['name']}: {p['role']}" for p in g['players'])
        try:
            await context.bot.send_message(chat_id=user_id, text=text)
            notice = '\n📩 فهرست نقش‌ها به چت خصوصی گرداننده ارسال شد.'
        except TelegramError:
            notice = '\n⚠️ ارسال خصوصی ممکن نشد. ابتدا چت خصوصی ربات را باز کن، /start بزن و دوباره تلاش کن.'
        save(context,chat_id,state)
        await edit_safely(query,players_text(g,notice),players_keyboard(g)); return

async def reveal(query, context, chat_id, user_id, param):
    state, g = get_game(context,chat_id,'mafia')
    try: token, raw_index = param.split(',',1); idx = int(raw_index)
    except ValueError: token, idx = '', -1
    if not g or token != g['token'] or g['phase'] != 'reveal' or not 0 <= idx < len(g['players']):
        await query.answer('بازی منقضی شده یا دکمه قدیمی است.',show_alert=True,cache_time=0); return
    if user_id != g['owner']:
        await query.answer('فقط گرداننده مجاز است نقش‌ها را نمایش دهد.',show_alert=True,cache_time=0); return
    if idx in g['seen']:
        await query.answer('این نقش قبلاً نمایش داده شده است.',show_alert=True,cache_time=0); return
    player = g['players'][idx]
    await query.answer(f"🕵️ {player['name']}\nنقش شما: {player['role']}\nپس از دیدن، این پنجره را ببندید.",show_alert=True,cache_time=0)
    g['seen'].append(idx); save(context,chat_id,state)
    await edit_safely(query,players_text(g),players_keyboard(g))

async def receive_names(update, context):
    chat, user, msg = update.effective_chat, update.effective_user, update.effective_message
    if not chat or not user or not msg or not msg.text: return
    state,g = get_game(context,chat.id,'mafia')
    if not g or g['phase'] != 'names' or g['owner'] != user.id: return
    names = [line.strip() for line in msg.text.splitlines() if line.strip()]
    if len(names) != g['count'] or any(len(n) > 40 for n in names) or len(set(names)) != len(names):
        await msg.reply_text(f"⚠️ دقیقاً {g['count']} نام غیرتکراری بفرست، هر نام در یک خط و حداکثر ۴۰ نویسه.",reply_markup=names_keyboard(g)); return
    prompt_id = g['prompt_id']
    assign(g,names); save(context,chat.id,state)
    try:
        await context.bot.edit_message_text(chat_id=chat.id,message_id=prompt_id,text=players_text(g),reply_markup=players_keyboard(g))
    except TelegramError:
        await msg.reply_text(players_text(g),reply_markup=players_keyboard(g))
