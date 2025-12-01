# CivilLink

**Real-time Politeness Firewall for Enterprise Support**

Enterprise Agents track

![MVP](https://img.shields.io/badge/status-MVP-brightgreen)
![Gemini 2.5](https://img.shields.io/badge/Gemini-2.5_Pro-blue)
![Python 3.13](https://img.shields.io/badge/Python-3.13-blue)

**A multi-agent politeness firewall that protects support agents from abuse, keeps conversation logs clean, and turns toxic customer support messages into civil, on-brand equivalents — with full forensic audit trail.**

No third-party moderation SaaS. No data leakage. Zero latency. One file.

---

## The Problem

Customer support, community platforms, forums, and internal tools are constantly exposed to rude, aggressive, or toxic messages. A single unfiltered toxic message can:

- Burn out support agents
- Trigger compliance investigations
- Become viral PR damage

Traditional approaches suffer from major drawbacks:

- Blocking everything → terrible user experience
- Third-party moderation APIs → privacy risks, cost, lack of control
- Doing nothing → brand damage and hostile environments

Keyword filters can be blind. Human moderation doesn’t scale.

You need a **transparent, context-aware, controllable, enterprise-grade politeness firewall**.

## The Solution – CivilLink

A sequentially orchestrated chain of four specialized LLM agents that:

- Detects tone in real time
- Rewrites rude messages politely in the correct voice (customer or agent)
- Validates meaning was preserved
- Logs full context **only** when a rewrite occurs

All under your control. All auditable. All <400 lines.

## Core Features

- Real-time tone detection (`rude` | `neutral` | `polite`)
- Context-aware polite rewriting
- Semantic fidelity scoring (`exact` | `high` | `low`)
- Complete incident logging with full JSON context (SQLite)
- Live per-agent input/output tracing
- Single-file, zero-config deployment

## ADK-Powered Architecture - Technical Highlights

- **Multi-agent system** → Sequential agents (ordered execution)
- **Custom tools** → Custom SQLite logging tool
- **Sessions** → Full session & state management via InMemorySessionService
- **Observability** → Complete logging of every agent’s input and output via LoggingPlugin

```mermaid
---
config:
  layout: dagre
---
flowchart LR
 subgraph AgentLayer["Multi Agent System Layer"]
    direction LR
        A1["PolitenessAgent"]
        A2["RewriteAgent"]
        A3["ClosenessAgent"]
        A4["LoggerAgent"]
  end
 subgraph ToolsLayer["Custom Tools Layer"]
    direction LR
        LogTool["log_full_json tool"]
  end
 subgraph PersistenceLayer["Persistence Layer"]
    direction LR
        SQLiteDB[("SQLite civil_link_log")]
  end
    A1 --> A2
    A2 --> A3
    A3 --> A4
    UserInput["User JSON Input"] --> A1
    A4 --> LogTool
    LogTool --> SQLiteDB
```

## Innovation Spotlight: Meaningful Use of LLM Agents

Four focused agents, one shared evolving JSON state:

- **PolitenessAgent** – classifies tone (rude / neutral / polite)
- **RewriteAgent** – instantly rewrites in the correct voice (customer <-> agent) using zero-shot role detection
- **ClosenessAgent** – scores semantic fidelity (exact / high / low) – built-in quality gate, no training data needed
- **LoggerAgent** – the only agent allowed side effects; conditionally persists full context via custom tool when a rewrite occurs

Separation of duties eliminates hallucinations, missed tool calls, and inconsistent logging – exactly what enterprises require.

## How It Works

```text
    JSON Input
        ↓
[PolitenessAgent]      → politeness_level + rewrite_required
        ↓
[RewriteAgent]         → polite rewrite + was_rewritten flag
        ↓
[ClosenessAgent]       → closeness_match (exact/high/low)
        ↓
[LoggerAgent]          → calls log_full_json() tool → writes to DB
        ↓
Enriched JSON + optional incident log
```

## Prerequisites

- Python 3.13 (or 3.11+)
- Google Gemini API key

## Quick Start

```shell
pip install google-generativeai google-adk
export GOOGLE_API_KEY="your-gemini-api-key"
python3 src/main.py
```

Then paste JSON payloads. Watch the magic live.

## Sample Inputs → Outputs

### 1. Rude customer → polite customer

**Input**

```json
{
  "customer_id": "123",
  "message": "What the hell is wrong with you? Fix it now!"
}
```

**Output (enriched)**

```json
{
  "customer_id": "123",
  "message": "What the hell is wrong with you? Fix it now!",
  "politeness_level": "rude",
  "rewrite_required": true,
  "was_rewritten": true,
  "current_message": "Hello, I'm experiencing an issue that requires your attention. Could you please assist me with getting this resolved?",
  "closeness_match": "high"
}
```

### 2. Rude agent → professional agent

**Input**

```json
{
  "provider_id": "456",
  "message": "If you actually bothered to pay attention to the guidelines, this wouldn’t be a problem."
}
```

**Output (enriched)**

```json
{
  "provider_id": "456",
  "message": "If you actually bothered to pay attention to the guidelines, this wouldn’t be a problem.",
  "politeness_level": "rude",
  "rewrite_required": true,
  "was_rewritten": true,
  "current_message": "To ensure we're aligned with the guidelines, I can point you to the specific section that addresses this. Let's work together to find a solution.",
  "closeness_match": "high"
}
```

## Immediate Term Roadmap

- Production REST API with scalable, enterprise-grade persistence and full multi-tenant audit vault
- Admin dashboard with pre/post views
- Closed-loop fine-tuning on low-closeness-match cases flagged by ClosenessAgent
- Smart escalation routing for high-frustration conversations

## Longer Term Roadmap

- Multi-language politeness + high-fidelity translation stack – making language-matched routing obsolete; the best agent anywhere serves any customer anywhere with full tone and safety preserved
- No-code policy & brand-voice engine (strictness sliders, banned phrases, industry templates) owned by compliance – never developers

## License

MIT – use it, ship it, sell it.
Built with Gemini 2.5 Pro + Google Agent Development Kit • 2025
For the Enterprise Agents track

## The Bottom Line

CivilLink turns LLM agents from experiments into infrastructure.  
With customer frustration at all-time highs and agent burnout through the roof, CivilLink is the firewall every support team needs.

---

`CivilLink: because the most enterprise thing you can do is teach a machine to stay calm when humans won’t.`
