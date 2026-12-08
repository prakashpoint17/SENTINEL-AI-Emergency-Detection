---
name: langgraph-agents
description: Agentic workflows for incident triage, operator copilot and threshold tuning. Use when adding LangGraph graphs, nodes, checkpoints, human review interrupts or LLM providers.
---

# langgraph-agents

## Placement rule
- LLMs and graphs run at INCIDENT level, never per frame.
- Detection and severity gating stay deterministic. The LLM may draft text and propose, never decide an emergency.
- Any high-impact escalation passes a human gate before dispatch.

## Graphs we build
1. `incident_graph` — context -> cross-check -> correlate -> assess -> (human gate) -> dispatch -> learn.
2. `autotune_graph` — nightly: feedback -> proposal -> shadow replay -> human approval -> apply.
3. `copilot` — tool-calling over read-only FastAPI endpoints (search incidents, camera status, analytics).

## State design
- `TypedDict` state with explicit, serialisable fields only (no frames, no model objects).
- Pass `incident_id` and evidence references, not large payloads.
- Every node returns a partial state update; never mutate in place.

## Reliability
- Compile with a checkpointer (`SqliteSaver` dev, Postgres prod) so a paused run can resume.
- Use `interrupt_before=["human_gate"]`, not sleeps or polling.
- Node failures retry with bounded attempts; on exhaustion route to a manual-review terminal node.
- Persist the graph run id on the incident for audit and replay.

## Provider abstraction
```python
class LLMProvider(Protocol):
    async def chat(self, messages: list[dict], schema: dict | None = None) -> dict: ...
```
- Default: Ollama local (`qwen3:4b`), fully offline and free.
- Fallbacks: Groq/Gemini free tier, or a template-only mode when no LLM is configured.
- Template-only mode must still produce a valid incident narrative; never leave the field empty.

## Prompting
- System prompt states: you summarise verified facts, you do not invent detections, you output JSON matching the schema.
- Provide camera context, zone, recent incident history and the verification scores.
- Reject/model-validate the output; if invalid, fall back to templates.
- Keep prompts in versioned files (`agents/prompts/`), not inline strings.

## Cost and privacy
- No PII in prompts; no frames, no faces. Text evidence only.
- Cache summaries per incident; do not re-run the LLM on every dashboard refresh.
