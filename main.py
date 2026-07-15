"""
Nano-GPT Web Search Proxy for Open WebUI.

Open WebUI's "external" web search engine sends:
    POST {external_url}
    Authorization: Bearer {external_api_key}
    {"query": "...", "count": N}

and expects a JSON array of {"link","title","snippet"} objects.

This proxy translates that request into a Nano-GPT Direct Web Search API call:
    POST https://nano-gpt.com/api/web
    Authorization: Bearer {NANOGPT_API_KEY}
    {"query": "...", "provider": "linkup", "depth": "standard", "outputType": "searchResults"}

and normalizes the Nano-GPT response into the format Open WebUI expects.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(
    title="Nano-GPT Web Search Proxy",
    description="Translates Open WebUI external web search requests to the Nano-GPT web search API.",
    version="1.0.0",
)

NANOGPT_API_URL = os.getenv("NANOGPT_API_URL", "https://nano-gpt.com/api/web")
NANOGPT_API_KEY = os.getenv("NANOGPT_API_KEY", "")
DEFAULT_PROVIDER = os.getenv("NANOGPT_PROVIDER", "linkup")
DEFAULT_DEPTH = os.getenv("NANOGPT_DEPTH", "standard")
DEFAULT_OUTPUT_TYPE = os.getenv("NANOGPT_OUTPUT_TYPE", "searchResults")
REQUEST_TIMEOUT = float(os.getenv("NANOGPT_TIMEOUT", "30"))


class SearchRequest(BaseModel):
    query: str
    count: int = Field(default=5, ge=1, le=50)


def _extract_results(data: Any) -> list[dict[str, Any]]:
    """Normalize the Nano-GPT response payload into a list of result dicts.

    Nano-GPT wraps results in {"data": [...], "metadata": {...}}.
    The shape of each item depends on the provider; we try common keys.
    """
    if isinstance(data, dict):
        payload = data.get("data", data)
    else:
        payload = data

    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list):
        return []

    results: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        link = (
            item.get("url")
            or item.get("link")
            or item.get("href")
            or item.get("source")
            or ""
        )
        title = (
            item.get("name")
            or item.get("title")
            or item.get("headline")
            or ""
        )
        snippet = (
            item.get("content")
            or item.get("snippet")
            or item.get("text")
            or item.get("description")
            or item.get("summary")
            or ""
        )
        results.append({"link": link, "title": title, "snippet": snippet})
    return results


@app.post("/search")
@app.post("/")
async def search(
    body: SearchRequest,
    request: Request,
    authorization: str | None = Header(default=None),
) -> JSONResponse:
    if not NANOGPT_API_KEY:
        return JSONResponse(
            status_code=500,
            content={"error": "NANOGPT_API_KEY environment variable is not set."},
        )

    nanogpt_payload: dict[str, Any] = {
        "query": body.query,
        "provider": DEFAULT_PROVIDER,
        "depth": DEFAULT_DEPTH,
        "outputType": DEFAULT_OUTPUT_TYPE,
    }

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {NANOGPT_API_KEY}"}

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.post(NANOGPT_API_URL, headers=headers, json=nanogpt_payload)
    except httpx.TimeoutException:
        return JSONResponse(
            status_code=504,
            content={"error": "Nano-GPT web search request timed out."},
        )
    except httpx.RequestError as exc:
        return JSONResponse(
            status_code=502,
            content={"error": f"Failed to reach Nano-GPT: {exc}"},
        )

    if resp.status_code != 200:
        return JSONResponse(
            status_code=resp.status_code,
            content={"error": f"Nano-GPT API error: {resp.text}"},
        )

    try:
        data = resp.json()
    except ValueError:
        return JSONResponse(
            status_code=502,
            content={"error": "Nano-GPT returned non-JSON response."},
        )

    results = _extract_results(data)[: body.count]
    return JSONResponse(content=results)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "provider": DEFAULT_PROVIDER}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8787")),
    )
