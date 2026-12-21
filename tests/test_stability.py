import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from main import build_application
from utils.processor import PerChatProcessor
from utils.state import StateStore

class StabilityTests(unittest.TestCase):
    def test_state_survives_restart(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as folder:
            path = Path(folder) / 'state.db'
            first = StateStore(path=path)
            first.set(-100, {'trivia': {'scores': [3]}})
            first.close()
            second = StateStore(path=path)
            self.assertEqual(second.get(-100), {'trivia': {'scores': [3]}})
            second.close()

    def test_order_per_chat_and_parallel_between_chats(self):
        async def scenario():
            processor, events = PerChatProcessor(), []
            async def job(name):
                events.append('start ' + name)
                await asyncio.sleep(0.05)
                events.append('end ' + name)
            await asyncio.gather(*(processor.process_update(N(effective_chat=N(id=c)), job(n))
                                   for c, n in ((1, 'a'), (1, 'b'), (2, 'c'))))
            return events
        events = asyncio.run(scenario())
        self.assertLess(events.index('end a'), events.index('start b'))
        self.assertLess(events.index('start c'), events.index('end a'))

    def test_application_builds(self):
        app = build_application('1:test', proxy='socks5://127.0.0.1:1080')
        self.assertEqual(app.update_processor.max_concurrent_updates, 64)

from unittest.mock import AsyncMock, MagicMock
from telegram.constants import ChatMemberStatus, ChatType
from telegram.error import BadRequest
from handlers.admin import end_game
from handlers import mafia, pantomime, trivia
from handlers.menu import callback_router
from utils.rate_limit import RateLimiter

class SafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_endgame_owner_and_admin(self):
        store = StateStore()
        store.set(-10, {'trivia': {'owner': 1}, 'mafia': {'owner': 2}})
        ctx = N(bot_data={'states': store})
        chat = N(id=-10, type=ChatType.SUPERGROUP, get_member=AsyncMock(return_value=N(status=ChatMemberStatus.MEMBER)))
        msg = N(sender_chat=None, reply_text=AsyncMock())
        update = N(effective_chat=chat, effective_user=N(id=3), effective_message=msg)
        await end_game(update, ctx)
        self.assertEqual(set(store.get(-10)), {'trivia', 'mafia'})
        update.effective_user.id = 1
        await end_game(update, ctx)
        self.assertEqual(set(store.get(-10)), {'mafia'})
        chat.get_member.return_value = N(status=ChatMemberStatus.ADMINISTRATOR)
        await end_game(update, ctx)
        self.assertEqual(store.get(-10), {})

    async def test_failed_mafia_alert_does_not_mark_seen(self):
        g = mafia.new_game(1)
        mafia.assign(g, [f'بازیکن {i}' for i in range(5)])
        store = StateStore(); store.set(10, {'mafia': g})
        context = N(bot_data={'states': store})
        q = N(answer=AsyncMock(side_effect=BadRequest('Query is too old')))
        with self.assertRaises(BadRequest):
            await mafia.reveal(q, context, 10, 1, g['token'] + ',0')
        self.assertEqual(g['seen'], [])

    async def test_old_query_is_ignored(self):
        q = MagicMock(data='menu:home:0', answer=AsyncMock(side_effect=BadRequest('Query is too old')))
        update = N(callback_query=q, effective_user=N(id=1), effective_chat=N(id=10))
        context = N(bot_data={'states': StateStore(), 'rate_limiter': RateLimiter(interval=0)})
        await callback_router(update, context)

    async def test_pantomime_phase_persisted_on_resume(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as folder:
            path = Path(folder) / 'state.db'
            store = StateStore(path=path)
            g = {'owner': 1, 'token': 'abcdef', 'phase': 'level', 'scores': [0], 'turn': 0, 'round': 1, 'used': {}, 'locked_easy': [], 'category': 'general', 'pending': None}
            store.set(10, {'pantomime': g})
            ctx = N(bot_data={'states': store, 'pantomime_words': {'general': {'title': 'عمومی'}}})
            q = N(edit_message_text=AsyncMock())
            await pantomime.open_page(q, ctx, 10, 1)
            store.close()
            restored = StateStore(path=path)
            self.assertEqual(restored.get(10)['pantomime']['phase'], 'category')
            restored.close()

    def test_seen_questions_preferred_across_games(self):
        q = {1: {'id': 1, 'level': 'easy'}, 2: {'id': 2, 'level': 'hard'}}
        for _ in range(20):
            self.assertEqual(trivia.select_question({'used': []}, q, seen=[1])['id'], 2)
