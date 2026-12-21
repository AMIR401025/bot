"""توابع مشترک برای بازی‌های گروهی در حافظه."""
import secrets

LEVELS = ('easy', 'medium', 'hard')
LABELS = {'easy': 'آسان', 'medium': 'متوسط', 'hard': 'سخت'}
POINTS = {'easy': 1, 'medium': 2, 'hard': 3}

def new_game(owner):
    return {'owner': owner, 'token': secrets.token_hex(3), 'phase': 'setup', 'scores': [], 'turn': 0, 'round': 0}

def scoreboard(g):
    if not g['scores']:
        return ''
    scores = ' | '.join(f"{'👥 جمعی' if len(g['scores']) == 1 else 'تیم ' + str(i + 1)}: {score}" for i, score in enumerate(g['scores']))
    turn = 'جمعی' if len(g['scores']) == 1 else f"تیم {g['turn'] + 1}"
    return f'📊 {scores}\n🎯 نوبت: {turn}'

def next_turn(g):
    g['turn'] = (g['turn'] + 1) % len(g['scores'])

def get_game(context, chat_id, kind):
    state = context.bot_data['states'].get(chat_id)
    return state, state.get(kind) if state else None

def save(context, chat_id, state):
    context.bot_data['states'].set(chat_id, state)
