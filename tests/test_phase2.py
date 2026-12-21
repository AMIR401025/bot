import random
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from handlers import hafez, esmfamil
from handlers.menu import callback_router, main_keyboard
from utils.state import StateStore
from utils.rate_limit import RateLimiter

class Phase2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.poems = hafez.load_poems(Path(__file__).resolve().parents[1] / 'data/hafez.json')

    def test_fifty_draws_without_repetition(self):
        state = {}
        poems = [hafez.draw_poem(state, self.poems, random.Random(i)) for i in range(50)]
        self.assertEqual(len({p['id'] for p in poems}), 50)
        self.assertTrue(all(len(hafez.render_poem(p)) <= 4096 for p in poems))

    def test_every_fortune_has_interpretation_and_fits(self):
        self.assertEqual(len(self.poems), 491)
        for poem in self.poems:
            rendered = hafez.render_poem(poem)
            self.assertIn('🔮 تعبیر فال:', rendered)
            self.assertIn(poem['interpretation'], rendered)
            self.assertLessEqual(len(rendered.encode('utf-16-le')) // 2, 4096)
            self.assertIn(poem['beyts'][3][1], rendered)

    def test_no_repeat_across_deck_boundary(self):
        state = {}
        poems = self.poems[:2]
        drawn = [hafez.draw_poem(state, poems)['id'] for _ in range(100)]
        self.assertTrue(all(a != b for a, b in zip(drawn, drawn[1:])))

    def test_letters_and_toggle(self):
        game = esmfamil.new_game()
        game['exclude_hard'] = True
        letters = []
        while (letter := esmfamil.draw_letter(game)) is not None:
            letters.append(letter)
        self.assertEqual(len(letters), len(set(letters)))
        self.assertFalse(set(letters) & esmfamil.HARD)
        game['exclude_hard'] = False
        self.assertIn(esmfamil.draw_letter(game), esmfamil.HARD)

    def test_button_sizes(self):
        for markup in [main_keyboard(), hafez.keyboard(), esmfamil.keyboard(esmfamil.new_game())]:
            for row in markup.inline_keyboard:
                for button in row:
                    self.assertLessEqual(len(button.callback_data.encode()), 64)

class RouterTests(unittest.IsolatedAsyncioTestCase):
    async def test_fast_click_receives_feedback(self):
        query = MagicMock(data='menu:home:0', answer=AsyncMock(), edit_message_text=AsyncMock())
        update = MagicMock(callback_query=query, effective_user=MagicMock(id=1), effective_chat=MagicMock(id=10))
        context = MagicMock()
        context.bot_data = {'rate_limiter': RateLimiter(interval=100), 'states': StateStore()}
        await callback_router(update, context)
        await callback_router(update, context)
        self.assertIn('آهسته', query.answer.await_args.args[0])
        self.assertEqual(query.answer.await_count, 2)

    async def test_open_and_draw_and_stale(self):
        query = MagicMock()
        query.answer = AsyncMock()
        query.edit_message_text = AsyncMock()
        user, chat = MagicMock(), MagicMock()
        user.id, chat.id = 1, 10
        update = MagicMock(callback_query=query, effective_user=user, effective_chat=chat)
        context = MagicMock()
        context.bot_data = {'states': StateStore(), 'rate_limiter': RateLimiter(interval=0),
                            'poems': hafez.load_poems(Path(__file__).resolve().parents[1] / 'data/hafez.json')}
        query.data = 'menu:open:hafez'
        await callback_router(update, context)
        query.data = 'hafez:draw:0'
        await callback_router(update, context)
        self.assertIn('غزل', query.edit_message_text.await_args.kwargs['text'])
        context.bot_data['states'].clear(chat.id)
        await callback_router(update, context)
        self.assertIn('منقضی', query.edit_message_text.await_args.kwargs['text'])
        self.assertEqual(query.answer.await_count, 3)
