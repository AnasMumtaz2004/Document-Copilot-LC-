import os
import json
from groq import Groq
from dotenv import load_dotenv

from Prompts.extract_fields_prompts import build_extraction_prompt

load_dotenv()

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))


def call_llm_extract(raw_text: str) -> dict:
    prompt = build_extraction_prompt(raw_text)
    
    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0
    )

    content = resp.choices[0].message.content

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {}
