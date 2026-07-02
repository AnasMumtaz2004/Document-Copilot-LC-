import os
import json
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")


def get_schema(path="configs/lc/schema.json"):
    with open(path) as f:
        return json.load(f)