import aiosqlite
import json
from typing import List, Any, Optional


async def init_db(db_path: str = "data/insights.db"):
    # ensure folder exists
    import os
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.executescript(
            """
        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            timestamp TEXT,
            text TEXT,
            metadata TEXT
        );

        CREATE TABLE IF NOT EXISTS insights (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT,
            timestamp TEXT,
            text TEXT,
            sentiment_score REAL,
            clusters TEXT,
            confidence REAL,
            reasoning TEXT,
            raw_response TEXT
        );
        """
        )
        await db.commit()


class ConversationRepository:
    def __init__(self, db_path: str = "data/insights.db"):
        self.db_path = db_path
        self.conn: Optional[aiosqlite.Connection] = None

    async def connect(self):
        self.conn = await aiosqlite.connect(self.db_path)
        self.conn.row_factory = aiosqlite.Row

    async def close(self):
        if self.conn:
            await self.conn.close()

    async def insert_conversation(self, conv_id: str, timestamp: str, text: str, metadata: dict):
        await self.conn.execute("INSERT OR REPLACE INTO conversations(id, timestamp, text, metadata) VALUES (?,?,?,?)",
                                (conv_id, timestamp, text, json.dumps(metadata)))
        await self.conn.commit()

    async def fetch_conversations_by_ids(self, ids: List[str]) -> List[dict]:
        q = "SELECT id, timestamp, text, metadata FROM conversations WHERE id IN ({})".format(
            ",".join(["?"] * len(ids)))
        cur = await self.conn.execute(q, ids)
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def insert_insight(self, conversation_id: str, timestamp: str, text: str, sentiment_score: float, clusters: list, confidence: float, reasoning: str, raw_response: dict):
        await self.conn.execute(
            "INSERT INTO insights(conversation_id, timestamp, text, sentiment_score, clusters, confidence, reasoning, raw_response) VALUES (?,?,?,?,?,?,?,?)",
            (conversation_id, timestamp, text, sentiment_score, json.dumps(clusters), confidence, reasoning, json.dumps(raw_response)))
        await self.conn.commit()

    async def query_insights(self, start_time: str, end_time: str, limit: int = 100, min_confidence: Optional[float] = None, sentiment: Optional[str] = None) -> List[Any]:
        params = [start_time, end_time]
        q = "SELECT conversation_id, timestamp, text, sentiment_score, clusters, confidence, reasoning FROM insights WHERE timestamp BETWEEN ? AND ?"
        if min_confidence is not None:
            q += " AND confidence >= ?"
            params.append(min_confidence)
        if sentiment is not None:
            if sentiment == "positive":
                q += " AND sentiment_score > 0"
            elif sentiment == "negative":
                q += " AND sentiment_score < 0"
            else:
                q += " AND sentiment_score = 0"
        q += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        cur = await self.conn.execute(q, params)
        rows = await cur.fetchall()
        out = []
        for r in rows:
            out.append({
                "conversation_id": r[0],
                "timestamp": r[1],
                "text": r[2],
                "grok_analysis": {
                    "sentiment_score": r[3],
                    "clusters": json.loads(r[4] if r[4] else "[]"),
                    "confidence": r[5],
                    "reasoning": r[6]
                }
            })
        return out

    async def count_insights(self, start_time: str, end_time: str, min_confidence: Optional[float] = None, sentiment: Optional[str] = None) -> int:
        params = [start_time, end_time]
        q = "SELECT COUNT(1) FROM insights WHERE timestamp BETWEEN ? AND ?"
        if min_confidence is not None:
            q += " AND confidence >= ?"
            params.append(min_confidence)
        if sentiment is not None:
            if sentiment == "positive":
                q += " AND sentiment_score > 0"
            elif sentiment == "negative":
                q += " AND sentiment_score < 0"
            else:
                q += " AND sentiment_score = 0"
        cur = await self.conn.execute(q, params)
        row = await cur.fetchone()
        return int(row[0])
