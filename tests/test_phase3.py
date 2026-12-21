import asyncio
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from handlers import pantomime, trivia
from handlers.menu import callback_router
from utils.state import StateStore
from utils.rate_limit import RateLimiter

DATA = Path(__file__).resolve().parents[1] / 'data'

class TeamTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ctx = MagicMock()
        self.ctx.bot_data = {'states': StateStore(), 'rate_limiter': RateLimiter(interval=0), 'pantomime_words': pantomime.load_words(DATA/'pantomime.json'), 'trivia_questions': trivia.load_questions(DATA/'trivia.json')}

    async def click(self, data, user=1, chat=10):
        query = MagicMock(data=data, answer=AsyncMock(), edit_message_text=AsyncMock())
        update = MagicMock(callback_query=query, effective_user=MagicMock(id=user), effective_chat=MagicMock(id=chat))
        await callback_router(update, self.ctx)
        self.assertEqual(query.answer.await_count, 1)
        return query

    def game(self, key='pantomime', chat=10):
        return self.ctx.bot_data['states'].get(chat)[key]

    async def start_panto(self):
        await self.click('menu:open:pantomime')
        g = self.game()
        await self.click(pantomime.cb('teams', g, '2'))
        await self.click(pantomime.cb('cat', g, 'general'))
        return g

    async def test_unlock_owner_and_scoring(self):
        g = await self.start_panto()
        # آسان از ابتدا باز است؛ افراد دیگر نمی‌توانند سطح را انتخاب کنند.
        await self.click(pantomime.cb('level', g, 'easy'), user=2)
        self.assertEqual(g['phase'], 'level')
        await self.click(pantomime.cb('level', g, 'easy'))
        self.assertEqual(g['phase'], 'pending')
        await self.click(pantomime.cb('judge', g, '1.yes'))
        self.assertEqual(g['scores'], [0, 0])
        q = await self.click(pantomime.cb('word', g, '1'), user=2)
        self.assertTrue(q.answer.await_args.kwargs['show_alert'])
        q = await self.click(pantomime.cb('word', g, '1'), user=3)
        self.assertIn('قبلاً', q.answer.await_args.args[0])
        await self.click(pantomime.cb('judge', g, '1.yes'))
        self.assertIn('general', g['locked_easy'])
        self.assertEqual(g['scores'], [1, 0]); self.assertEqual(g['turn'], 1)
        await self.click(pantomime.cb('judge', g, '1.yes'))
        self.assertEqual(g['scores'], [1, 0])
        await self.click(pantomime.cb('categories', g))
        await self.click(pantomime.cb('cat', g, 'general'))
        await self.click(pantomime.cb('level', g, 'easy'))
        self.assertEqual(g['phase'], 'level')
        await self.click(pantomime.cb('level', g, 'hard'))
        await self.click(pantomime.cb('word', g, '2'), user=3)
        await self.click(pantomime.cb('judge', g, '2.no'))
        self.assertNotIn('general', g['locked_easy'])
        self.assertEqual(g['scores'], [1, 0]); self.assertEqual(g['turn'], 0)
        await self.click(pantomime.cb('categories', g))
        await self.click(pantomime.cb('cat', g, 'general'))
        await self.click(pantomime.cb('level', g, 'easy'))
        self.assertEqual(g['phase'], 'pending')

    async def test_category_unlock_is_separate_and_sessions(self):
        g = await self.start_panto()
        self.ctx.bot_data['states'].set(11, {'pantomime': {'marker': 1}})
        # سختِ قبلی برای آینده اعتبار ذخیره نمی‌کند.
        await self.click(pantomime.cb('level', g, 'hard'))
        await self.click(pantomime.cb('word', g, '1'))
        await self.click(pantomime.cb('judge', g, '1.yes'))
        await self.click(pantomime.cb('categories', g))
        await self.click(pantomime.cb('cat', g, 'general'))
        await self.click(pantomime.cb('level', g, 'easy'))
        await self.click(pantomime.cb('word', g, '2'))
        await self.click(pantomime.cb('judge', g, '2.no'))
        self.assertIn('general', g['locked_easy'])
        await self.click(pantomime.cb('categories', g))
        await self.click(pantomime.cb('cat', g, 'digital'))
        await self.click(pantomime.cb('level', g, 'easy'))
        self.assertEqual(g['phase'], 'pending')
        self.assertEqual(self.game(chat=11)['marker'], 1)
        self.assertEqual(g['scores'], [3, 0])

    async def test_quiz_scoring_owner_and_replay(self):
        await self.click('menu:open:trivia')
        g=self.game('trivia')
        await self.click(trivia.cb('teams',g,'2'))
        q=self.ctx.bot_data['trivia_questions'][g['question_id']]
        data=trivia.cb('answer',g,f"1.{q['id']}.0")
        await self.click(data,user=2)
        self.assertEqual(g['scores'],[0,0]); self.assertEqual(g['phase'],'question')
        await self.click(data)
        self.assertEqual(g['scores'],[{'easy':1,'medium':2,'hard':3}[q['level']],0])
        before=list(g['scores'])
        await self.click(data)
        self.assertEqual(g['scores'],before)
        await self.click(trivia.cb('next',g))
        self.assertNotEqual(g['question_id'],q['id'])
        self.assertEqual(g['turn'],1)

    async def test_expiry_and_stale_tokens(self):
        g=await self.start_panto(); old=pantomime.cb('level',g,'hard')
        await self.click(pantomime.cb('new',g))
        q=await self.click(old)
        self.assertIn('قدیمی',q.edit_message_text.await_args.kwargs['text'])
        self.ctx.bot_data['states'].clear(10)
        q=await self.click(pantomime.cb('word',g,'1'))
        self.assertIn('منقضی',q.answer.await_args.args[0])

    def test_load_user_data_and_button_sizes(self):
        self.assertEqual(len(self.ctx.bot_data['trivia_questions']),91)
        self.assertEqual(len(self.ctx.bot_data['pantomime_words']),3)
        for cat in self.ctx.bot_data['pantomime_words'].values():
            for lev in ('easy','medium','hard'): self.assertEqual(len(cat[lev]),25)
        from handlers.team_game import new_game
        g=new_game(1);g.update(round=1,locked_easy=[])
        markups=[pantomime.setup_keyboard(g),pantomime.categories_keyboard(g,self.ctx.bot_data['pantomime_words']),pantomime.level_keyboard(g,'general'),pantomime.round_keyboard(g),trivia.setup_keyboard(g)]
        for q in self.ctx.bot_data['trivia_questions'].values(): markups.append(trivia.question_keyboard(g,q))
        for m in markups:
            for row in m.inline_keyboard:
                for btn in row:self.assertLessEqual(len(btn.callback_data.encode('utf8')),64)
