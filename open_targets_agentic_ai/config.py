# config.py

import os

# Open Targets API — base URL (used by opentarget.ot_config for httpx client)
OPEN_TARGETS_GRAPHQL_URL = "https://api.platform.opentargets.org/api/v4/graphql"

# Groq API settings
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.3-70b-versatile"  # Options: llama-3.3-70b-versatile, mixtral-8x7b-32768, gemma2-9b-it
TEMPERATURE = 0.2
MAX_TOKENS = 2000

CACHE_DIR = "data/cache/"
LOG_DIR = "data/logs/"
MEMORY_DIR = "data/memory/"

USE_MEMORY = True
USE_VALIDATION = True
USE_LLM = True  # Set to False to fall back to rule-based agents
MAX_AGENT_STEPS = 5
