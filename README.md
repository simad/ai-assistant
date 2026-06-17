# Astra — a local-first, multi-agent assistant runtime

> ⚠️ **This is a learning project, not a product.** I built it to understand how an
> agent runtime works by reconstructing a lite version of the OpenClaw core from
> scratch. It's not a serious attempt at a polished AI assistant, it's not maintained
> as one, and it's not meant to be used by anyone but me. Read it as a study, not a tool.

Astra is a personal-assistant **runtime**: a multi-agent loop with persistent vector
memory, tool use behind approval gates, and an "autonomic nervous system" that fires
scheduled reflexes proactively. It runs **entirely on local models via [Ollama](https://ollama.com)** —
no cloud, no API keys.

It's a deliberately **lite implementation of the core ideas behind OpenClaw**, built to
understand how that kind of agent runtime works from the inside. It intentionally drops
the gateway / port-exposure layer — there's no server and nothing listening, by design,
for security: Astra runs as a **laptop-only local assistant**, which it has done
successfully in day-to-day use.

The biology metaphor isn't just branding: the structure was mapped out in parallel with
studying the nervous system and brain, as a fun mirror between how a runtime is wired and
how a body is.

| Layer (`src/`)        | Responsibility |
|-----------------------|----------------|
| `skin/`               | Textual TUI + an `EventBus` pub/sub that decouples agents from the UI |
| `brain/`              | the agent turn loop, multi-agent routing, vector memory (mem0 + Chroma), session compaction |
| `brain/autonomic.py`  | a background scheduler that fires proactive **reflexes** (cron-style) |
| `peripheral/`         | LLM I/O via the OpenAI-compatible Ollama client |
| `skills/`             | tools the agents can call (shell w/ an allowlist, calendar, habits) |
| `system/`             | logging, event bus, natural-language date parsing |

## How it works

- **Agent turn loop** (`brain/agents.py`): streams tokens, runs tool calls, and offloads
  heavy tool work to a separate "executor" model, then synthesizes the result.
- **Memory** (`brain/memory.py`): mem0 extracts durable facts and stores them in a local
  Chroma vector DB; relevant memories are retrieved and injected into each turn.
- **Autonomic reflexes** (`brain/autonomic.py`): a daemon thread runs `schedule` jobs.
  The seeded `morning_reflex` fires a daily greeting — the simplest demonstration of
  proactive, unprompted agent behavior.
- **Approval gates** (`skills/tools.py`): shell commands run against an allowlist.

## Run it

> Heads-up: this is a portfolio project. It runs, but you supply the heavy lifting —
> a working Ollama install and the models. Model names in `brain/agents.py` and
> `brain/memory.py` are illustrative; swap them for tags you have pulled locally.

```bash
# 1. Install Ollama and pull some models (examples — use what you have)
ollama pull llama3.1:8b

# 2. Python deps
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. (Optional) configure a persona; defaults to persona.example.json otherwise
cp persona.example.json persona.json   # then edit

# 4. (Optional) wire up the calendar skill
export ASTRA_ICAL_URL="https://.../basic.ics"

# 5. Run
python app.py
```

## Known rough edges

- Model tags are placeholders; set them to models you have in Ollama.
- The calendar skill is a no-op until `ASTRA_ICAL_URL` is set.
