import asyncio
from collections import defaultdict
from telegram.ext import BaseUpdateProcessor

class PerChatProcessor(BaseUpdateProcessor):
    """گفتگوهای مختلف هم‌زمان، رویدادهای یک گفتگو به ترتیب."""
    def __init__(self, max_updates=64):
        super().__init__(max_updates)
        self._locks = defaultdict(asyncio.Lock)

    async def do_process_update(self, update, coroutine):
        chat = getattr(update, 'effective_chat', None)
        async with self._locks[chat.id if chat else None]:
            await coroutine

    async def initialize(self):
        pass

    async def shutdown(self):
        pass
