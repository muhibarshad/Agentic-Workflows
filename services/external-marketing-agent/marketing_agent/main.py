"""
External Marketing Agent — an independently deployed A2A service.

  GET  /.well-known/agent-card.json
  POST /            JSON-RPC 2.0: message/send, tasks/get
Auth: X-API-Key must equal EXTERNAL_AGENT_API_KEY.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request

from marketing_agent.skills import SKILLS

API_KEY = os.environ.get("EXTERNAL_AGENT_API_KEY", "dev-marketing-agent-key")
PUBLIC_URL = os.environ.get("EXTERNAL_AGENT_PUBLIC_URL", "http://localhost:8010")

app = FastAPI(title="External Marketing Agent", version="1.0.0")
TASKS: dict[str, dict] = {}


def agent_card() -> dict:
    return {
        "protocolVersion": "0.3.0",
        "name": "ExternalMarketingAgent",
        "description": "Specialized marketing agent for campaign creation",
        "url": PUBLIC_URL,
        "version": "1.0.0",
        "preferredTransport": "JSONRPC",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {
                "id": "campaign_concept",
                "name": "Campaign concept",
                "description": "Big idea, hooks and channel mix for a campaign",
                "tags": ["marketing"],
            },
            {
                "id": "content_generation",
                "name": "Content generation",
                "description": "Short social posts for a product",
                "tags": ["content"],
            },
            {
                "id": "audience_research",
                "name": "Audience research",
                "description": "Candidate audience segments for a location",
                "tags": ["research"],
            },
        ],
        "securitySchemes": {
            "apiKey": {"type": "apiKey", "name": "X-API-Key", "in": "header"}
        },
        "security": [{"apiKey": []}],
        "provider": {"organization": "AetherOS Partners"},
    }


@app.get("/.well-known/agent-card.json")
async def card():
    return agent_card()


@app.get("/health")
async def health():
    return {"status": "ok"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@app.post("/")
async def rpc(request: Request, x_api_key: str | None = Header(default=None)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    body = await request.json()
    req_id, method, params = (
        body.get("id"),
        body.get("method"),
        body.get("params") or {},
    )
    if method == "tasks/get":
        task = TASKS.get(params.get("id"))
        if not task:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32001, "message": "Task not found"},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": task}
    if method != "message/send":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": "Method not found"},
        }
    message = params.get("message") or {}
    data: dict = {}
    for part in message.get("parts", []):
        if part.get("kind") == "data":
            data.update(part.get("data") or {})
    skill = data.pop("skill", None) or (message.get("metadata") or {}).get(
        "skill", "campaign_concept"
    )
    task_id = uuid4().hex
    if skill not in SKILLS:
        task = {
            "kind": "task",
            "id": task_id,
            "contextId": message.get("contextId") or task_id,
            "status": {"state": "rejected", "timestamp": _now()},
            "artifacts": [],
            "history": [message],
        }
    else:
        result = SKILLS[skill](data)
        task = {
            "kind": "task",
            "id": task_id,
            "contextId": message.get("contextId") or task_id,
            "status": {"state": "completed", "timestamp": _now()},
            "artifacts": [
                {
                    "artifactId": uuid4().hex,
                    "name": skill,
                    "parts": [{"kind": "data", "data": result}],
                }
            ],
            "history": [message],
        }
    TASKS[task_id] = task
    return {"jsonrpc": "2.0", "id": req_id, "result": task}
