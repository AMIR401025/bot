"""پایان دادن به بازی‌های قفل‌شده."""
from telegram.constants import ChatMemberStatus, ChatType
from telegram.error import TelegramError

GAMES = ('pantomime', 'trivia', 'mafia')

async def end_game(update, context):
    chat, user, msg = update.effective_chat, update.effective_user, update.effective_message
    if not chat or not user or not msg:
        return
    store = context.bot_data['states']
    state = store.get(chat.id) or {}
    owned = [k for k in GAMES if k in state and state[k].get('owner') == user.id]
    is_admin = chat.type == ChatType.PRIVATE or bool(msg.sender_chat and msg.sender_chat.id == chat.id)
    if not is_admin and any(k in state and k not in owned for k in GAMES):
        try:
            member = await chat.get_member(user.id)
            is_admin = member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
        except TelegramError:
            # اجازه صاحب بازی به اتصال getChatMember وابسته نیست.
            is_admin = False
    ended = [k for k in GAMES if k in state and (is_admin or k in owned)]
    for key in ended:
        del state[key]
    if ended:
        store.set(chat.id, state)
        await msg.reply_text('✅ بازی پایان یافت. با /menu دوباره شروع کنید.')
    else:
        await msg.reply_text('بازی‌ای نیست که شما اجازه پایان دادنش را داشته باشید.')
