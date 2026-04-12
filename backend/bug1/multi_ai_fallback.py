import google.generativeai as genai

# ADD MULTIPLE KEYS HERE
import os
from dotenv import load_dotenv

load_dotenv()

API_KEYS = [
    os.getenv("GEMINI_API_KEY_1"),
    os.getenv("GEMINI_API_KEY_2"),
    os.getenv("GEMINI_API_KEY_3"),
    os.getenv("GEMINI_API_KEY_4"),
]

# MODELS (all free-tier supported)
MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-8b",
    "gemini-2.0-pro",
    "gemini-2.5-pro"
]


def generate_prompt(text):
    return f"""
You are a strict fact-checking AI.

Verify this claim:

{text}

Return STRICT JSON:
{{
  "status": "Supported / Refuted / Uncertain",
  "confidence": number (0-100),
  "summary": "short explanation"
}}
"""


def multi_model_verify(text):
    prompt = generate_prompt(text)

    # Try all keys + models
    for key in API_KEYS:
        try:
            genai.configure(api_key=key)

            for model_name in MODELS:
                try:
                    model = genai.GenerativeModel(model_name)

                    response = model.generate_content(prompt)

                    if response and response.text:
                        print(f"[INFO] Used {model_name} with key")
                        return response.text

                except Exception as model_error:
                    print(f"[WARN] Model failed: {model_name}", model_error)
                    continue

        except Exception as key_error:
            print("[ERROR] Key failed", key_error)
            continue

    # FINAL FALLBACK
    return """
{
  "status": "Uncertain",
  "confidence": 50,
  "summary": "All models failed."
}
"""