# External Marketing Agent (A2A)

A separately deployed agent that AetherOS's Marketing agent can delegate to
over the A2A protocol. Deterministic and offline (no external AI API).

```bash
cd services/external-marketing-agent
EXTERNAL_AGENT_API_KEY=dev-marketing-agent-key uvicorn marketing_agent.main:app --port 8010
curl localhost:8010/.well-known/agent-card.json
```

Register it in AetherOS (owner/admin):

```bash
curl -X POST localhost:8000/api/a2a/agents -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"base_url":"http://localhost:8010","api_key":"dev-marketing-agent-key"}'
```

From then on `sell_products` campaigns include the external concept; if the
agent is down, AetherOS falls back to its local Marketing agent (circuit
breaker + graceful degradation).
