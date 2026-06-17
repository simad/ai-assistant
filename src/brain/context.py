from config import SESSIONS_DIR
from src.peripheral.openai import client
import json
import os
# ─── Session Management ───

def get_session_path(session_key):
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    safe_key = session_key.replace(":", "_").replace("/", "_")
    return os.path.join(SESSIONS_DIR, f"{safe_key}.jsonl")

def load_session(session_key):
    path = get_session_path(session_key)
    messages = []
    if os.path.exists(path):
        with open(path, "r") as f:
            for line in f:
                if line.strip():
                    try:
                        messages.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
    return messages

def append_message(session_key, message):
    with open(get_session_path(session_key), "a") as f:
        f.write(json.dumps(message) + "\n")

def save_session(session_key, messages):
    with open(get_session_path(session_key), "w") as f:
        for msg in messages:
            f.write(json.dumps(msg) + "\n")

# ─── Compaction ───

def estimate_tokens(messages):
    return sum(len(json.dumps(m)) for m in messages) // 4

def compact_session(session_key, messages):
    from src.brain.agents import AGENTS
    if estimate_tokens(messages) < 100_000:
        return messages
    split = len(messages) // 2
    old, recent = messages[:split], messages[split:]
    print("\n  📦 Compacting session history...")
    response = client.chat.completions.create(model=AGENTS["executor"]["model"],
                                              max_tokens=2000,
                                              messages=[{
                                                  "role": "user",
                                                  "content": (
                                                      "Summarize this conversation concisely. Preserve key facts, "
                                                      "decisions, and open tasks:\n\n"
                                                      f"{json.dumps(old, indent=2)}"
                                                  )
                                              }])
    summary = response.choices[0].message.content
    compacted = [{"role": "system", "content": "[Summary of previous context]: " + summary}] + recent
    save_session(session_key, compacted)
    return compacted
