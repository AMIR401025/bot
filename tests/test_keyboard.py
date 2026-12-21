import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from telegram import ReplyKeyboardMarkup, InlineKeyboardMarkup, Update, Message, Chat, User
from handlers.menu import start, keyboard_action, START_BUTTON, MENU_BUTTON, HELP_BUTTON
from main import build_application

class KeyboardTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_shows_reply_and_inline_keyboards(self):
        message = SimpleNamespace(reply_text=AsyncMock(), text='/start')
        await start(SimpleNamespace(effective_message=message), None)
        self.assertEqual(message.reply_text.await_count, 2)
        calls = message.reply_text.await_args_list
        keyboard = calls[0].kwargs['reply_markup']
        self.assertIsInstance(keyboard, ReplyKeyboardMarkup)
        self.assertEqual([button.text for button in keyboard.keyboard[0]], [START_BUTTON, MENU_BUTTON, HELP_BUTTON])
        self.assertTrue(keyboard.resize_keyboard)
        self.assertIsInstance(calls[1].kwargs['reply_markup'], InlineKeyboardMarkup)

    async def test_keyboard_menu_and_help(self):
        msg = SimpleNamespace(reply_text=AsyncMock(), text=MENU_BUTTON)
        update = SimpleNamespace(effective_message=msg)
        await keyboard_action(update, None)
        self.assertIn('انتخاب کن', msg.reply_text.await_args.args[0])
        msg.reply_text.reset_mock(); msg.text = HELP_BUTTON
        await keyboard_action(update, None)
        self.assertIn('/endgame', msg.reply_text.await_args.args[0])

    def test_keyboard_handler_is_before_names_handler(self):
        app = build_application('1:test')
        handlers = app.handlers[0]
        keyboard = next(i for i,h in enumerate(handlers) if getattr(h,'callback',None) is keyboard_action)
        from handlers.mafia import receive_names
        names = next(i for i,h in enumerate(handlers) if getattr(h,'callback',None) is receive_names)
        self.assertLess(keyboard,names)
