import asyncio
import json
import os
from typing import List, Optional
from .repository import ConversationRepository
from .grok_client import GrokClient
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


class Processor:
    def __init__(self, repo: ConversationRepository, batch_size: int = 32, batch_interval: float = 2.0):
        self.repo = repo
        self.queue: asyncio.Queue = asyncio.Queue()
        self.batch_size = batch_size
        self.batch_interval = batch_interval
        self._task: Optional[asyncio.Task] = None
        self._stop = asyncio.Event()
        # Use real Grok API if XAI_API_KEY is set, otherwise mock
        use_mock = not os.getenv("XAI_API_KEY")
        self.grok = GrokClient(use_mock=use_mock)

    async def start(self):
        self._stop.clear()
        self._task = asyncio.create_task(self._run())

    async def stop(self):
        self._stop.set()
        if self._task:
            await self._task

    async def enqueue(self, conv_id: str):
        await self.queue.put(conv_id)

    async def _run(self):
        while not self._stop.is_set():
            batch = []
            try:
                # wait for at least one item
                item = await asyncio.wait_for(self.queue.get(), timeout=self.batch_interval)
                batch.append(item)
            except asyncio.TimeoutError:
                # no item in interval
                pass

            # pull up to batch_size items without waiting
            while len(batch) < self.batch_size:
                try:
                    item = self.queue.get_nowait()
                    batch.append(item)
                except asyncio.QueueEmpty:
                    break

            if not batch:
                continue

            # fetch conversations
            convs = await self.repo.fetch_conversations_by_ids(batch)
            texts = [c["text"] for c in convs]

            # call grok in batch
            try:
                results = await self.grok.analyze_batch(texts)
            except Exception as e:
                # re-enqueue items with backoff
                for cid in batch:
                    await self.queue.put(cid)
                await asyncio.sleep(1)
                continue

            # persist insights
            for conv, res in zip(convs, results):
                ts = datetime.now(timezone.utc).isoformat()
                sentiment = res.get("sentiment_score", 0.0)
                clusters = res.get("clusters", [])
                confidence = res.get("confidence", 0.0)
                reasoning = res.get("reasoning", "")
                await self.repo.insert_insight(conv["id"], ts, conv["text"], sentiment, clusters, confidence, reasoning, res)
