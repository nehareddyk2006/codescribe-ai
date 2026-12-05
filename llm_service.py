import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load credentials and model configuration
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from environment")

# Initialize Gemini client
client = genai.Client(api_key=API_KEY)


def generate_text(prompt, system_instruction=None):
    """
    Send a prompt to Gemini and return its text response.
    """

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=0.2,
    )

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=config,
        )

        if not response.text:
            raise RuntimeError("Gemini returned an empty response")

        return response.text

    except Exception as error:
        raise RuntimeError(
            f"Gemini generation failed: {error}"
        ) from error
