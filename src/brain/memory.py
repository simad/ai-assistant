import os
from datetime import datetime
from config import WORKSPACE, MEMORY_DIR, PERSONA
from src.skin.terminal import Colors
from src.peripheral.openai import client
from mem0 import Memory
CUSTOM_PROMPT = """
[SYSTEM: RESPONSE MUST BE ONLY JSON. NO PROSE. NO MARKDOWN BLOCKS.]
You are a high-precision Information Extraction engine. Your goal is to identify and extract 
PERMANENT user facts, preferences, and goals while ignoring conversational filler.

GUIDELINES:
1. Extract: Age, Birthdays, Career details, Fitness goals/PRs, Coding preferences, timelines, facts, general user info.
2. Ignore: Greetings ("Hi", "Hello"), Current emotions ("I'm happy"), 
   Transitory states ("I'm hungry", "I'm going to the store"), and 
   Questions about the current weather or time..
3. When dealing with dates, always try to use absolute dates (ie. on February 20, 2026) as opposed to relative (ie. today, tomorrow)
EXAMPLES   
   Input: "Hi Astra, how are you? I'm 38 today."
Output: {
  "facts": ["User turned 38 on February 20, 2026", "User birth year: 1988"]
}

Input: "I'm heading to the gym to hit my 100kg deadlift goal."
Output: {
  "facts": ["Goal: 100kg Deadlift"]
}

Input: "What time is it in Malta? I'm feeling a bit tired."
Output: {"facts": []}

Input: "I really hate using JavaScript, I much prefer Python for TUIs."
Output: {
  "facts": ["Dislikes JavaScript", "Prefers Python for TUI development" ]
}

"""
class AstraMemory:
    def __init__(self):
        # Local configuration: No Cloud, No Subscriptions
        config = {
            "vector_store": {
                "provider": "chroma",
                "config": {
                    "collection_name": "astra_v1",
                    "path": "./.astra_memory_db",
                }
            },
            "llm": {
                "provider": "ollama",
                "config": {
                    "model": "qwen3.5:35b-a3b",
                    "ollama_base_url": "http://localhost:11434",
                }
            },
            "embedder": {
                "provider": "ollama",
                "config": {
                    "model": "qwen3-embedding:4b",
                    "ollama_base_url": "http://localhost:11434"
                }
            },
            "custom_fact_extraction_prompt": CUSTOM_PROMPT,
            "version": "v1.1"
        }
        # We use the open-source Memory class
        self.memory = Memory.from_config(config)
        self.user_id = PERSONA["user_id"]

    def store(self, messages):
        """Extracts facts from text and saves them locally."""
        # Mem0 automatically looks for facts in the text
        return self.memory.add(messages, user_id=self.user_id)

    def retrieve(self, query: str):
        """Semantic search for relevant context."""
        try:
            results = self.memory.search(query, user_id=self.user_id)
            # Format the results into a string for Astra's prompt
            if not results or not isinstance(results, list):
                return ""

            facts = []
            for res in results:
                # If it's already a dictionary, grab the 'memory' key
                if isinstance(res, dict) and 'memory' in res:
                    facts.append(res['memory'])
                # If the library returned raw strings for some reason
                elif isinstance(res, str):
                    facts.append(res)

            return "\n".join([f"- {f}" for f in facts])

        except Exception as e:
            # This will now show up in your new TUI log block!
            print(f"Memory Retrieval Error: {e}")
            return ""

astra_mem = AstraMemory()

def mark_habit(habit_name, status):
    filepath = os.path.join(WORKSPACE, "habits.md")
    with open(filepath, "r") as f:
        content = f.read()

    # Mapping statuses to Neuro-Icons
    icons = {"done": "✅", "rest": "☕️", "missed": "❌"}
    icon = icons.get(status, "✅")

    # Logic: Find the row for the habit and replace the first ⬚ (Today)
    lines = content.split('\n')
    updated = False
    for i, line in enumerate(lines):
        if habit_name.lower() in line.lower() and "⬚" in line:
            lines[i] = line.replace("⬚", icon, 1)
            updated = True
            break

    if updated:
        with open(filepath, "w") as f:
            f.write('\n'.join(lines))
        return f"Logged {habit_name} as {status}. Synapse updated."
    return "Could not find an active slot for today. Is the table initialized?"

def update_memory(key, new_info, update_type):
    from src.brain.agents import AGENTS, switch_model

    filepath = os.path.join(MEMORY_DIR, f"{key}.md")

    if not os.path.exists(filepath):
        return f"Error: Memory key '{key}' doesn't exist. Use save_memory first."

    # 1. Read the old state
    with open(filepath, "r") as f:
        old_content = f.read()

    # Inside execute_tool for update_memory
    update_type = update_type

    if update_type == "replace":
        task_instruction = "REPLACE the old information entirely. The old data is now incorrect or irrelevant."
    else:
        task_instruction = "PRESERVE the history. Add the new info as a chronological update (timeline/table)."
    # 2. Use the REASONER (DeepSeek) to merge the facts
    # This prevents the "Squat 80 AND Squat 85" confusion
    print(f"{Colors.HEADER}  🧠 Neuro-Plasticity: Updating {key}: {new_info}{Colors.ENDC}")
    merge_prompt = f"""
        Old Memory: {old_content}
        New Information: {new_info}
        Instruction: {task_instruction}
        Return ONLY the final updated markdown content.
        """

    orchestrator_model = AGENTS["main"]["model"]
    executor_model = AGENTS["executor"]["model"]
    switch_model(orchestrator_model, executor_model)
    try:
        updated_content = client.chat.completions.create(
            model=executor_model,
            messages=[{"role": "user", "content": merge_prompt}]
        ).choices[0].message.content
    finally:
        switch_model(executor_model, orchestrator_model)
    # 3. Write it back
    with open(filepath, "w") as f:
        f.write(updated_content)

    print(f"Memory '{key}' updated via Neuro-Plasticity.")
    return True

def save_memory(key, content):
    filepath = os.path.join(MEMORY_DIR, f"{key}.md")

    with open(filepath, "a") as f:
        f.write(f"\n\n--- Entry: {datetime.now()} ---\n{content}")
    return f"Saved to {key}. No reasoning required."

def search_memory(query):
    query = query.lower()
    results = []
    if os.path.exists(MEMORY_DIR):
        for fname in os.listdir(MEMORY_DIR):
            if fname.endswith(".md"):
                with open(os.path.join(MEMORY_DIR, fname), "r") as f:
                    content = f.read()
                if any(w in content.lower() for w in query.split()):
                    results.append(f"--- {fname} ---\n{content}")
    return "\n\n".join(results) if results else "No matching memories found."
