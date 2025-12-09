# Conversation Insights - Prototype (Python)

A production-ready prototype for analyzing Twitter (X) conversations using Grok-4 AI. This platform ingests conversation data, performs sentiment analysis, identifies topic clusters, and detects knowledge gaps and trends.

## Features

- **FastAPI backend** with async processing:
  - `POST /api/v1/conversations` — queue a conversation for Grok analysis
  - `GET /api/v1/insights` — retrieve analyzed insights with filters
  
- **Real Grok-4 Integration** via xAI API:
  - Sentiment analysis (-1.0 to 1.0 scale)
  - Topic clustering (delivery, billing, refunds, product feedback, etc.)
  - Confidence scores and detailed reasoning
  - Retry logic with exponential backoff (4 attempts)
  - Rate limiting (outbound ~10 calls/sec)

- **Production-Ready Architecture**:
  - Async SQLite storage (`aiosqlite`) for conversations and insights
  - Background processor with batch optimization
  - Inbound rate limiting (100 req/sec)
  - Request validation and error handling
  - Docker containerization

## Quick Start (Local)

### Prerequisites
- Python 3.9+
- xAI API key (get from https://console.x.ai/)

### Setup

1. Create virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

2. Set your API key

```powershell
$env:XAI_API_KEY='xai-YOUR_KEY_HERE'
```

3. Run the app

```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

### Test Grok Integration

```powershell
python test_grok.py xai-YOUR_KEY_HERE
```

Expected output:
```
Testing Grok-4 API with 4 conversations...

✓ Successfully analyzed conversations!

1. Text: My order is late and I haven't received any tracking info...
   Sentiment: -0.70
   Clusters: delivery_problems
   Confidence: 0.95
   Reasoning: Customer expresses frustration over late order and missing tracking info...
```

## Docker Deployment

### Build and Run

```bash
docker-compose up --build
```

Or provide API key:

```bash
export XAI_API_KEY='xai-YOUR_KEY_HERE'
docker-compose up --build
```

The app will be available at `http://localhost:8000`

## API Usage

### Submit a Conversation for Analysis

```bash
curl -X POST "http://localhost:8000/api/v1/conversations" \
  -H "Content-Type: application/json" \
  -d '{"text": "My order is late and I need a refund"}'
```

**Response (202 Accepted):**
```json
{
  "status": "accepted",
  "conversation_id": "conv_a1b2c3d4",
  "message": "Conversation queued for analysis"
}
```

### Retrieve Insights

```bash
curl "http://localhost:8000/api/v1/insights?start_time=2025-11-05T00:00:00&end_time=2025-11-06T00:00:00&limit=10"
```

**Response:**
```json
{
  "insights": [
    {
      "conversation_id": "conv_a1b2c3d4",
      "timestamp": "2025-11-05T21:15:00Z",
      "text": "My order is late and I need a refund",
      "grok_analysis": {
        "sentiment_score": -0.65,
        "clusters": ["delivery_problems"],
        "confidence": 0.90,
        "reasoning": "Negative sentiment regarding delivery delays and refund request"
      }
    }
  ],
  "metadata": {
    "total_count": 523,
    "returned_count": 1,
    "start_time": "2025-11-05T00:00:00Z",
    "end_time": "2025-11-06T00:00:00Z"
  }
}
```

### Query Parameters

**POST /api/v1/conversations:**
- `text` (required): The conversation text
- `id` (optional): Custom conversation ID
- `timestamp` (optional): ISO8601 timestamp (defaults to now)
- `metadata` (optional): Custom metadata dict

**GET /api/v1/insights:**
- `start_time` (required): ISO8601 start timestamp
- `end_time` (required): ISO8601 end timestamp
- `limit` (optional): Max results (default 100, max 1000)
- `min_confidence` (optional): Filter by confidence (0.0-1.0)
- `sentiment` (optional): Filter by `positive`, `negative`, or `neutral`

## Grok Analysis Details

### Sentiment Score
- **-1.0 to -0.5**: Strongly negative (complaints, frustration)
- **-0.5 to 0**: Slightly negative
- **0 to 0.5**: Neutral to slightly positive
- **0.5 to 1.0**: Strongly positive (praise, satisfaction)

### Topic Clusters
- `delivery_problems` — shipping, tracking, late orders
- `billing_issues` — charges, payments, incorrect billing
- `refunds` — refund requests, returns, cancellations
- `product_feedback` — feature requests, product reviews
- `praise` — positive comments, thank yous
- `unanswered_question` — unresolved inquiries
- `general` — miscellaneous conversations

### Confidence Score
- **0.8-1.0**: High confidence
- **0.6-0.8**: Medium confidence
- **< 0.6**: Low confidence (may need human review)

## Architecture

```
┌─────────────────────────────────────────┐
│  FastAPI Server (main.py)               │
│  - POST /api/v1/conversations           │
│  - GET /api/v1/insights                 │
│  - Inbound rate limiting (100 req/s)    │
└─────────────┬───────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────┐
│  SQLite Database (data/insights.db)     │
│  - conversations table                  │
│  - insights table                       │
└─────────────────────────────────────────┘
              ▲
              │
┌─────────────┴───────────────────────────┐
│  Background Processor (processor.py)    │
│  - Batch conversations (32 per batch)   │
│  - Call Grok-4 API (~10 calls/sec)      │
│  - Store insights in SQLite             │
└─────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────┐
│  GrokClient (grok_client.py)            │
│  - xAI API integration                  │
│  - Prompt engineering for JSON output   │
│  - Retry with exponential backoff       │
│  - Response validation                  │
└─────────────────────────────────────────┘
```

## Files

- `app/main.py` — FastAPI application and endpoints
- `app/grok_client.py` — xAI Grok-4 API client
- `app/processor.py` — Background worker for batch processing
- `app/repository.py` — Async SQLite data access layer
- `app/rate_limiter.py` — Inbound request rate limiter
- `requirements.txt` — Python dependencies
- `Dockerfile` — Container image definition
- `docker-compose.yml` — Local development setup
- `test_grok.py` — Test Grok integration
- `test_api.py` — Test API endpoints
- `.env.example` — Environment variable template

## Scaling to Production

To scale this prototype for high-volume production use:

1. **Database**: Replace SQLite with PostgreSQL for concurrency
2. **Queue**: Use Redis or Kafka for persistent job queues
3. **Caching**: Cache Grok responses for identical texts
4. **Monitoring**: Add Prometheus/Grafana for metrics
5. **Authentication**: Implement OAuth2/JWT for API security
6. **Logging**: Centralize logs with ELK or Datadog
7. **Load Balancing**: Use nginx/HAProxy for multiple instances
8. **Batching**: Leverage Grok bulk API if available

## Testing

Run the Grok integration test:

```bash
python test_grok.py <xai-api-key>
```

Run the API integration test (requires server running):

```bash
# In one terminal
python -m uvicorn app.main:app --port 8000

# In another terminal
python test_api.py
```

## Troubleshooting

**"XAI_API_KEY not set" error**
- Ensure the API key is exported: `export XAI_API_KEY='xai-...'`
- In Docker, pass via environment: `docker-compose up` with `.env` file

**"rate_limited" error**
- Grok API rate limit exceeded; retry after the suggested delay
- The client implements automatic retry with exponential backoff

**No insights after POST**
- Processing is asynchronous; wait 2-3 seconds before querying
- Check the `GET /api/v1/insights` endpoint with a wider time range

**"Connection refused" (Docker)**
- Ensure the port mapping is correct: `docker ps`
- Check server logs: `docker-compose logs insights-app`

## License

MIT
