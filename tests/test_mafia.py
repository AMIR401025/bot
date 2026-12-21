import unittest
from collections import Counter
from unittest.mock import AsyncMock, MagicMock
from telegram.error import Forbidden
from handlers import mafia
from handlers.menu import callback_router
from utils.state import StateStore
from utils.rate_limit import RateLimiter

class MafiaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.context = MagicMock()
        self.context.bot_data = {'states': StateStore(), 'rate_limiter': RateLimiter(interval=0)}
        self.context.bot = MagicMock(send_message=AsyncMock(), edit_message_text=AsyncMock())
    async def click(self, data, user=1, chat=10):
        q=MagicMock(data=data,answer=AsyncMock(),edit_message_text=AsyncMock())
        q.message.message_id=123
        u=MagicMock(callback_query=q,effective_user=MagicMock(id=user),effective_chat=MagicMock(id=chat))
        await callback_router(u,self.context)
        self.assertEqual(q.answer.await_count,1)
        return q
    def game(self, chat=10):
        return self.context.bot_data['states'].get(chat)['mafia']
    async def setup_game(self,n):
        await self.click('menu:open:mafia')
        g=self.game()
        for _ in range(n-5): await self.click(mafia.cb('count',g,'1'))
        await self.click(mafia.cb('roles',g))
        return g
    async def test_eight_and_twelve_roles_no_public_role_leak(self):
        for n in (8,12):
            g=await self.setup_game(n)
            for key in ('godfather','doctor','detective','sniper'):
                await self.click(mafia.cb('toggle',g,key))
            await self.click(mafia.cb('mafiacount',g,'1'))
            await self.click(mafia.cb('names',g))
            await self.click(mafia.cb('default',g))
            self.assertEqual(len(g['players']),n)
            self.assertEqual(Counter(p['role'] for p in g['players']),Counter({'مافیای ساده':2,'گادفادر':1,'دکتر':1,'کارآگاه':1,'اسنایپر':1,'شهروند':n-6}))
            denied=await self.click(mafia.cb('reveal',g,'0'),user=2)
            self.assertIn('گرداننده',denied.answer.await_args.args[0]); self.assertEqual(g['seen'],[])
            for i, p in enumerate(g['players']):
                q=await self.click(mafia.cb('reveal',g,str(i)))
                self.assertIn(p['role'],q.answer.await_args.args[0])
                self.assertTrue(q.answer.await_args.kwargs['show_alert'])
                public=q.edit_message_text.await_args.kwargs['text']
                self.assertNotIn('نقش شما:',public)
            self.assertEqual(len(g['seen']),n)
            await self.click(mafia.cb('new',g))
            self.context.bot_data['states'].clear(10)
    async def test_invalid_roles(self):
        g=await self.setup_game(5)
        for key in ('godfather','doctor','detective','sniper'): await self.click(mafia.cb('toggle',g,key))
        await self.click(mafia.cb('mafiacount',g,'1'))
        q=await self.click(mafia.cb('names',g))
        self.assertEqual(g['phase'],'roles');self.assertIn('بیش از',q.edit_message_text.await_args.kwargs['text'])
    async def test_names_validation_owner_and_private_full(self):
        g=await self.setup_game(5)
        await self.click(mafia.cb('names',g))
        message=MagicMock(text='یک\nدو',reply_text=AsyncMock())
        update=MagicMock(effective_chat=MagicMock(id=10),effective_user=MagicMock(id=1),effective_message=message)
        await mafia.receive_names(update,self.context)
        self.assertEqual(g['phase'],'names');message.reply_text.assert_awaited_once()
        message.text='آرش\nبهرام\nپری\nدارا\nسارا'
        update.effective_user.id=2
        await mafia.receive_names(update,self.context);self.assertEqual(g['phase'],'names')
        update.effective_user.id=1
        await mafia.receive_names(update,self.context)
        self.assertEqual(g['phase'],'reveal');self.assertEqual(g['players'][0]['name'],'آرش')
        await self.click(mafia.cb('full',g))
        sent=self.context.bot.send_message.await_args.kwargs
        self.assertEqual(sent['chat_id'],1); self.assertIn('آرش:',sent['text'])
        self.context.bot.send_message.side_effect=Forbidden('blocked')
        q=await self.click(mafia.cb('full',g))
        self.assertIn('/start',q.edit_message_text.await_args.kwargs['text'])
        self.assertNotIn('نقش شما:',q.edit_message_text.await_args.kwargs['text'])
    async def test_group_isolation_expiry_and_max_buttons(self):
        g=await self.setup_game(5)
        await self.click('menu:open:mafia',user=2,chat=11)
        self.assertNotEqual(self.game(11)['token'],g['token'])
        old=mafia.cb('reveal',g,'0')
        self.context.bot_data['states'].clear(10)
        q=await self.click(old)
        self.assertIn('منقضی',q.answer.await_args.args[0])
        g=mafia.new_game(1);g['count']=25;mafia.assign(g,[f'بازیکن {i}' for i in range(25)])
        for markup in (mafia.count_keyboard(g),mafia.roles_keyboard(g),mafia.names_keyboard(g),mafia.players_keyboard(g)):
            for row in markup.inline_keyboard:
                for button in row:self.assertLessEqual(len(button.callback_data.encode()),64)
