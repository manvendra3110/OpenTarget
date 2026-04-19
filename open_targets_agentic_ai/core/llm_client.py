# core/llm_client.py

import requests

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass


class GroqClient:
    """Client for the Groq cloud LLM API."""

    API_URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile"):
        self.api_key = api_key
        self.model = model

    def generate(
        self, prompt: str, temperature: float = 0.2, max_tokens: int = 2000
    ) -> str:
        """Send a prompt to Groq and return the generated text."""
        response = requests.post(
            self.API_URL,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=120,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    def is_available(self) -> bool:
        """Check if the Groq API is reachable with a valid key."""
        try:
            resp = requests.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=10,
            )
            return resp.status_code == 200
        except requests.ConnectionError:
            return False
