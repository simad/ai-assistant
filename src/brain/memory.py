from config import PERSONA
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
