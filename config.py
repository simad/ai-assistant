import os
import json
OLLAMA_BASE = 'http://localhost:11434'

# The Root of the Assistant's Physical World (next to this file)
WORKSPACE = os.path.join(os.path.dirname(__file__), ".workspace")

# Specialized Sub-regions (Brain Lobes)
SESSIONS_DIR = os.path.join(WORKSPACE, "sessions")
MEMORY_DIR = os.path.join(WORKSPACE, "memory")

# Administrative / Regulatory Files
APPROVALS_FILE = os.path.join(WORKSPACE, "exec-approvals.json")
REFLEXES_FILE = os.path.join(WORKSPACE, "brain/autonomic_reflexes.json")
HABITS_FILE = os.path.join(WORKSPACE, "memory/habits.json")

# Ensure the "Biology" exists before we start
for directory in [WORKSPACE, SESSIONS_DIR, MEMORY_DIR]:
    os.makedirs(directory, exist_ok=True)

# ─── Persona ───
# Loads the local persona.json if present, else the committed example.
PERSONA_FILE = os.path.join(os.path.dirname(__file__), "persona.json")
PERSONA_EXAMPLE = os.path.join(os.path.dirname(__file__), "persona.example.json")

def load_persona():
    path = PERSONA_FILE if os.path.exists(PERSONA_FILE) else PERSONA_EXAMPLE
    with open(path) as f:
        return json.load(f)

PERSONA = load_persona()

DEBUG_MODE = False
