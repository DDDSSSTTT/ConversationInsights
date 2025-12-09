# Conversation Insights - Setup & Deployment Guide

## Overview

This is a production-ready Python prototype for analyzing Twitter (X) conversations using **Grok-4 AI** via the xAI API. The platform:

- Ingests conversation data asynchronously
- Performs sentiment analysis and topic clustering using Grok
- Stores insights in SQLite
- Exposes REST API for submission and retrieval
- Implements rate limiting and error handling
- Runs in Docker for easy deployment

## Prerequisites

- **Python 3.9+** (local development)
- **Docker & Docker Compose** (containerized deployment)
- **xAI API Key** (get from https://console.x.ai/)

## Local Development Setup

### 1. Clone and Navigate

```bash
cd d:\ConversationInsights\ConversationInsights
```

### 2. Create Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

Or use the provided script:

```powershell
.\setup.bat
```

### 3. Set API Key

```powershell
$env:XAI_API_KEY='xai-YourXaiApiKeyHere'
```

### 4. Test Grok Integration

```powershell
python test_grok.py xai-YourXaiApiKeyHere
```

Expected output shows sentiment analysis, topic clusters, and confidence scores for sample conversations.

### 5. Run the Server

```powershell
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Server will be available at `http://localhost:8000`

### 6. Test API

In a new terminal:

```powershell
python test_api.py
```

Or use curl:

```powershell
# Submit a conversation
curl -X POST "http://localhost:8000/api/v1/conversations" `
  -H "Content-Type: application/json" `
  -d '{"text": "My order is late and I need a refund"}'

# Query insights (wait 2-3 seconds for processing)
curl "http://localhost:8000/api/v1/insights?start_time=2025-01-01T00:00:00&end_time=2026-01-01T00:00:00&limit=10"
```

## Docker Deployment

### Quick Start

```bash
export XAI_API_KEY='xai-YourXaiApiKeyHere'
docker-compose up --build
```

The app will run on `http://localhost:8000`

### Using .env File

Create `.env` file in project root:

```
XAI_API_KEY=xai-YourXaiApiKeyHere
```

Then run:

```bash
docker-compose up --build
```

### Verify Deployment

```bash
curl http://localhost:8000/api/v1/conversations \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"text": "This is a test conversation"}'
```

Should return `202 Accepted` with a conversation ID.

## Project Structure

```
ConversationInsights/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI endpoints and startup
│   ├── grok_client.py       # xAI Grok-4 API client
│   ├── processor.py         # Background batch processor
│   ├── repository.py        # SQLite data access layer
│   └── rate_limiter.py      # Inbound rate limiting
├── data/                     # SQLite database (created at runtime)
├── sample_data/
│   └── sample.csv           # Sample conversations for testing
├── Dockerfile               # Container image definition
├── docker-compose.yml       # Local development setup
├── requirements.txt         # Python dependencies
├── README.md               # Full documentation
├── test_grok.py           # Test Grok integration
├── test_api.py            # Test API endpoints
├── run.py                 # Entry point for Docker
├── setup.bat              # Windows setup script
└── .env.example           # Environment variable template
```

## API Endpoints

### POST /api/v1/conversations

Submit a conversation for Grok analysis.

**Request:**
```json
{
  "text": "My order hasn't arrived yet",
  "timestamp": "2025-11-05T21:15:00Z",
  "metadata": {}
}
```

**Response (202 Accepted):**
```json
{
  "status": "accepted",
  "conversation_id": "conv_a1b2c3d4",
  "message": "Conversation queued for analysis"
}
```

**Rate Limit:**
- 100 requests/second (per server instance)
- Returns `429 Too Many Requests` if exceeded

### GET /api/v1/insights

Retrieve analyzed insights with filters.

**Query Parameters:**
- `start_time` (required): ISO8601 timestamp
- `end_time` (required): ISO8601 timestamp
- `limit` (optional): Max results (default 100, max 1000)
- `min_confidence` (optional): Filter by confidence (0.0-1.0)
- `sentiment` (optional): `positive`, `negative`, or `neutral`

**Response (200 OK):**
```json
{
  "insights": [
    {
      "conversation_id": "conv_a1b2c3d4",
      "timestamp": "2025-11-05T21:15:00Z",
      "text": "My order hasn't arrived yet",
      "grok_analysis": {
        "sentiment_score": -0.7,
        "clusters": ["delivery_problems"],
        "confidence": 0.95,
        "reasoning": "Customer expresses concern about order delivery..."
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

## Grok Analysis Details

Each conversation is analyzed by Grok-4 for:

### Sentiment Score (-1.0 to 1.0)
- **< -0.5**: Strongly negative (complaints, frustration)
- **-0.5 to 0**: Mildly negative
- **0 to 0.5**: Neutral to slightly positive
- **> 0.5**: Strongly positive (praise, satisfaction)

### Topic Clusters
- `delivery_problems` — shipping delays, tracking issues
- `billing_issues` — payment errors, incorrect charges
- `refunds` — refund/return requests
- `product_feedback` — feature requests, product reviews
- `praise` — positive feedback, thanks
- `unanswered_question` — unresolved inquiries
- `general` — miscellaneous topics

### Confidence (0.0 to 1.0)
Grok's confidence in the analysis:
- **0.9-1.0**: High confidence (use as-is)
- **0.6-0.9**: Medium confidence (acceptable)
- **< 0.6**: Low confidence (may need human review)

## Error Handling & Troubleshooting

### Common Issues

**"XAI_API_KEY not set"**
- Export the variable: `export XAI_API_KEY='xai-...'`
- In Docker, ensure `.env` file is present in project root

**"rate_limit_exceeded" (429)**
- Wait the suggested time before retrying
- The client implements automatic exponential backoff

**"No insights after POST"**
- Insights are processed asynchronously (2-3 second delay)
- Use wider time ranges in GET queries

**"Connection refused" (Docker)**
- Verify container is running: `docker ps`
- Check logs: `docker-compose logs insights-app`
- Ensure port 8000 is not in use: `netstat -an | findstr 8000`

## Performance & Scaling

### Current Limits (Single Instance)
- Inbound: 100 requests/second
- Grok outbound: ~10 calls/second
- Batch size: 32 conversations per batch
- Processing interval: 2 seconds

### Scaling to Production

1. **Database**: Replace SQLite with PostgreSQL for concurrent writes
2. **Queue**: Use Redis/Kafka instead of in-memory asyncio.Queue
3. **Load Balancing**: Run multiple instances behind nginx
4. **Caching**: Cache identical text analyses
5. **Monitoring**: Add Prometheus + Grafana
6. **Security**: Implement OAuth2/JWT authentication

### Estimated Capacity
- **1 instance**: ~5,000-10,000 conversations/day
- **N instances**: Scale linearly with database capacity

## Development

### Running Tests

```bash
# Test Grok integration
python test_grok.py <api-key>

# Test API endpoints (requires server running)
python test_api.py
```

### Adding Features

1. **New endpoints**: Add to `app/main.py`
2. **Database schema changes**: Update `app/repository.py`
3. **Grok prompt updates**: Edit prompt in `app/grok_client.py`
4. **Rate limiting changes**: Adjust `app/rate_limiter.py`

### Dependencies

See `requirements.txt`:
- `fastapi` — Web framework
- `uvicorn` — ASGI server
- `aiosqlite` — Async SQLite
- `httpx` — Async HTTP client
- `tenacity` — Retry logic
- `pydantic` — Data validation

## Deployment Checklist

- [ ] xAI API key obtained
- [ ] `.env` file created with API key
- [ ] Docker and Docker Compose installed
- [ ] Port 8000 is available
- [ ] Test Grok integration passes
- [ ] Docker image builds successfully
- [ ] Container starts without errors
- [ ] API endpoints respond with 200/202

## Support & Resources

- **xAI Documentation**: https://docs.x.ai/
- **FastAPI Docs**: https://fastapi.tiangolo.com/
- **Docker Docs**: https://docs.docker.com/

## License

MIT
