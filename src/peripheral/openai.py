import requests
from openai import OpenAI
from config import OLLAMA_BASE

client = OpenAI(base_url=f'{OLLAMA_BASE}/v1', api_key='ollama')

def ollama_set_model(model: str, keep_alive: str | int = "5m"):
    """
    Load or unload a model in Ollama.
    In neuro-terms: Priming a specific neural pathway.
    """
    try:
        response = requests.post(f"{OLLAMA_BASE}/api/generate", json={
            "model": model,
            "prompt": "",
            "keep_alive": keep_alive,
        })
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"⚠️ [IO] Failed to prime model {model}: {e}")
