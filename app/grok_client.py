import asyncio
import os
from typing import List, Dict, Any, Optional
from tenacity import retry, stop_after_attempt, wait_exponential
import httpx
import json
import logging

logger = logging.getLogger(__name__)


class GrokError(Exception):
    pass


class GrokClient:
    """Grok client using xAI API (Grok-4) with retry logic, batching, and outbound rate limiting."""

    def __init__(self, api_key: Optional[str] = None, use_mock: bool = False):
        self.api_key = api_key or os.getenv("XAI_API_KEY")
        self.endpoint = "https://api.x.ai/v1/chat/completions"
        self.model = "grok-4"
        self.use_mock = use_mock
        # semaphore to limit outbound calls to ~10/sec
        self._semaphore = asyncio.Semaphore(10)

    async def _rate_slot(self):
        # acquire and hold for ~0.1s to enforce ~10 calls/sec
        async with self._semaphore:
            await asyncio.sleep(0.1)

    @retry(reraise=True, stop=stop_after_attempt(4), wait=wait_exponential(multiplier=0.5, min=0.5, max=5))
    async def analyze_batch(self, texts: List[str]) -> List[Dict[str, Any]]:
        await self._rate_slot()
        if self.use_mock:
            return [self._mock_analysis(t) for t in texts]
        return await self._call_grok_batch(texts)

    async def _call_grok_batch(self, texts: List[str]) -> List[Dict[str, Any]]:
        if not self.api_key:
            raise GrokError("XAI_API_KEY not set")

        results = []
        for text in texts:
            try:
                result = await self._analyze_single(text)
                results.append(result)
            except Exception as e:
                logger.error(f"Error analyzing text: {e}")
                raise GrokError(f"Failed to analyze text: {e}")
        return results

    async def _analyze_single(self, text: str) -> Dict[str, Any]:
        """Call Grok-4 API to analyze a single conversation."""
        prompt = f"""Analyze this customer support conversation and provide insights in JSON format.

Conversation: {text}

Respond ONLY with valid JSON (no markdown, no extra text) in this exact format:
{{
  "sentiment_score": <float between -1.0 and 1.0>,
  "clusters": [<list of topic categories>],
  "confidence": <float between 0.0 and 1.0>,
  "reasoning": "<brief explanation>"
}}

Guidance:
- sentiment_score: -1.0 (very negative) to 1.0 (very positive)
- clusters: Choose from: delivery_problems, billing_issues, refunds, product_feedback, praise, unanswered_question, general
- confidence: How confident are you in this analysis?
"""

        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            }
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,  # low temperature for consistency
            }
            try:
                resp = await client.post(self.endpoint, json=payload, headers=headers)
            except Exception as e:
                raise GrokError(f"HTTP request failed: {e}")

            if resp.status_code == 429:
                raise GrokError("rate_limited")
            if resp.status_code >= 500:
                raise GrokError(f"server_error: {resp.status_code}")
            if resp.status_code != 200:
                raise GrokError(f"API error {resp.status_code}: {resp.text}")

            try:
                js = resp.json()
            except Exception:
                raise GrokError("invalid_json_response")

            # Extract content from Grok response
            if "choices" not in js or not js["choices"]:
                raise GrokError("No choices in response")

            content = js["choices"][0].get("message", {}).get("content", "")
            if not content:
                raise GrokError("Empty content in response")

            # Parse the JSON from Grok's response
            try:
                # Try to extract JSON from the response (in case there's extra text)
                start = content.find("{")
                end = content.rfind("}") + 1
                if start >= 0 and end > start:
                    json_str = content[start:end]
                    result = json.loads(json_str)
                else:
                    raise json.JSONDecodeError("No JSON found", content, 0)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse Grok JSON: {content}")
                raise GrokError(f"invalid_grok_json: {e}")

            # Validate required fields
            if not isinstance(result.get("sentiment_score"), (int, float)):
                raise GrokError("Missing or invalid sentiment_score")
            if not isinstance(result.get("clusters"), list):
                raise GrokError("Missing or invalid clusters")
            if not isinstance(result.get("confidence"), (int, float)):
                raise GrokError("Missing or invalid confidence")

            return result

    def _mock_analysis(self, text: str) -> Dict[str, Any]:
        """Mock analysis for testing without API calls."""
        import random
        lower = text.lower()
        sentiment = 0.0
        if any(w in lower for w in ["not", "no", "never", "bad", "delay", "late", "hate", "wait"]):
            sentiment = -0.6 + random.random() * 0.2
        elif any(w in lower for w in ["love", "great", "thanks", "awesome", "good", "quick"]):
            sentiment = 0.6 + random.random() * 0.2
        else:
            sentiment = random.uniform(-0.2, 0.2)

        clusters = []
        if any(k in lower for k in ["order", "delivery", "ship", "tracking", "late"]):
            clusters.append("delivery_problems")
        if any(k in lower for k in ["refund", "return", "cancel"]):
            clusters.append("refunds")
        if any(k in lower for k in ["payment", "charge", "billing", "charged"]):
            clusters.append("billing_issues")
        if any(k in lower for k in ["update", "when", "when will"]):
            clusters.append("unanswered_question")
        if sentiment > 0.3:
            clusters.append("praise")
        if not clusters:
            clusters.append("general")

        confidence = min(0.95, 0.5 + abs(sentiment) * 0.5)

        return {
            "sentiment_score": round(sentiment, 3),
            "clusters": clusters,
            "confidence": round(confidence, 2),
            "reasoning": "Analysis based on keyword patterns and sentiment indicators.",
        }
