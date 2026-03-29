import requests
import os
from dotenv import load_dotenv
import re
import json

# Load .env from backend directory explicitly
#backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#env_path = os.path.join(backend_dir, ".env")
load_dotenv()

API_KEY = os.getenv("API_KEY")
#URL = os.getenv("API_URL")

DEFAULT_MODEL = os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat")
DEFAULT_MAX_TOKENS = int(os.getenv("OPENROUTER_MAX_TOKENS", "1000"))
DEFAULT_TEMPERATURE = float(os.getenv("OPENROUTER_TEMPERATURE", "0.2"))


def call_llm(messages, model=None, max_tokens=None, temperature=None):
    selected_model = model or DEFAULT_MODEL

    try:
        # 🔥 SAFETY FIX
        if isinstance(messages, str):
            messages = [{"role": "user", "content": messages}]

        if isinstance(messages, dict):
            messages = [messages]

        if not isinstance(messages, list):
            return "API Error: messages must be a list"

        print("MESSAGES SENT TO LLM:", messages)

        # ✅ CHECK API KEY BEFORE CALLING
        if not API_KEY:
            return "API Error: API_KEY not configured. Set it in .env file."

        # ✅ CALL API
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": selected_model,
                "messages": messages,
                "max_tokens": max_tokens or DEFAULT_MAX_TOKENS,
                "temperature": temperature or DEFAULT_TEMPERATURE
            }
        )

        # ✅ DEBUG (CORRECT)
        
        print("STATUS CODE:", response.status_code)
        print("RAW TEXT:", response.text)

        # ✅ HANDLE ERROR STATUS
        if response.status_code != 200:
            return f"API Error ({response.status_code}): {response.text}"

        # ✅ SAFE JSON PARSE
        try:
            data = response.json()
        except Exception:
            return f"API Error: Invalid JSON → {response.text}"

        # ✅ HANDLE API ERROR
        if "error" in data:
            return f"API Error: {data['error'].get('message', 'Unknown error')}"

        # ✅ VALIDATE RESPONSE
        if "choices" not in data:
            return f"Invalid response format: {data}"

        return data["choices"][0]["message"]["content"]

    except Exception as e:
        print("LLM EXCEPTION:", e)
        return f"Error: {e}"

# ---------------- CLEAN JSON ---------------- #

def clean_json_output(text):
    try:
        if not isinstance(text, str):
            text = str(text)

        text = re.sub(r"```json|```", "", text, flags=re.IGNORECASE)
        text = text.strip()

        match = re.search(r"\{.*\}", text, re.DOTALL)

        if match:
            return json.loads(match.group(0))

        return {"raw": text}

    except Exception as e:
        return {
            "raw": text,
            "error": str(e)
        }


# ---------------- CLEAN TEXT ---------------- #

def clean_output(text):
    try:
        text = str(text)

        # Remove backticks but keep code
        text = text.replace("```", "")

        # Remove markdown formatting
        text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
        text = re.sub(r"\*(.*?)\*", r"\1", text)

        # Remove headings
        text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)

        # Remove horizontal lines
        text = re.sub(r"-{3,}", "", text)

        # Clean symbols
        text = re.sub(r"[#*`]", "", text)

        # Fix spacing
        text = re.sub(r"\n{3,}", "\n\n", text)

        text = format_code_blocks(text)
        return text

    except Exception:
        return str(text)


# ---------------- FORMAT CODE ---------------- #

def format_code_blocks(text):
    lines = text.split("\n")
    formatted = []
    inside_code = False
    code_buffer = []

    for line in lines:
        if line.strip().lower() == "code:":
            inside_code = True
            formatted.append("<b>Code:</b>")
            continue

        if inside_code:
            if line.strip().lower().startswith("step") or \
               line.strip().lower().startswith("explanation"):

                if code_buffer:
                    formatted.append(
                        "<pre><code>" + "\n".join(code_buffer) + "</code></pre>"
                    )
                    code_buffer = []

                inside_code = False
                formatted.append(line)
            else:
                code_buffer.append(line)
        else:
            formatted.append(line)

    if code_buffer:
        formatted.append(
            "<pre><code>" + "\n".join(code_buffer) + "</code></pre>"
        )

    return "\n".join(formatted)