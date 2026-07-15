# Nano-GPT Web Search Proxy for Open WebUI

A lightweight proxy that lets **Open WebUI** use the **Nano-GPT Direct Web Search API** (Linkup provider) via the built-in **"External"** web search engine — no Open WebUI code changes required.

## How it works

```
Open WebUI  --POST {query,count}-->  this proxy  --POST {query,provider:linkup,...}-->  nano-gpt.com/api/web
           <--[{link,title,snippet}]--            <--{data:[...],metadata:{...}}--
```

Open WebUI's `external` search engine sends `{"query": "...", "count": N}` with `Authorization: Bearer <key>`. The proxy translates this into a Nano-GPT web search request and normalizes the response into the `[{link, title, snippet}]` format Open WebUI expects.

## Quick start (Docker)

1. Copy `.env.example` to `.env` and set your Nano-GPT API key:
   ```bash
   cp .env.example .env
   # edit .env: NANOGPT_API_KEY=sk-...
   ```

2. Build and run:
   ```bash
   docker compose up -d --build
   ```

The proxy is now listening on `http://localhost:8787`.

## Quick start (Python without Docker)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export NANOGPT_API_KEY=sk-...
uvicorn main:app --host 0.0.0.0 --port 8787
```

## Configure Open WebUI

In **Admin Panel → Settings → Web Search**:

| Field | Value |
|-------|-------|
| Web Search Engine | **External** |
| URL | `http://localhost:8787/search` (or `http://nanogpt-websearch-proxy:8787/search` if Open WebUI runs in Docker) |
| API Key | any non-empty string (e.g. `proxy`) — the proxy ignores this; the real key is `NANOGPT_API_KEY` |

If Open WebUI runs in Docker, make sure both containers are on the same Docker network so Open WebUI can reach the proxy by container name.

## Configuration (environment variables)

| Variable | Default | Description |
|----------|---------|-------------|
| `NANOGPT_API_KEY` | *(required)* | Your Nano-GPT API key |
| `NANOGPT_API_URL` | `https://nano-gpt.com/api/web` | Nano-GPT endpoint |
| `NANOGPT_PROVIDER` | `linkup` | Search provider |
| `NANOGPT_DEPTH` | `standard` | `standard` (fast, $0.006) or `deep` ($0.06) |
| `NANOGPT_OUTPUT_TYPE` | `searchResults` | Output mode |
| `NANOGPT_TIMEOUT` | `30` | Request timeout in seconds |
| `PORT` | `8787` | Proxy listen port |

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/search` | Search endpoint (used by Open WebUI) |
| `POST` | `/` | Same as `/search` (fallback) |
| `GET` | `/health` | Health check |

## Verify

```bash
# Health
curl http://localhost:8787/health

# Search test (replace key with anything; real key is in proxy env)
curl -X POST http://localhost:8787/search \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer proxy" \
  -d '{"query": "latest AI news", "count": 3}'
```
