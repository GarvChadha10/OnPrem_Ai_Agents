import json
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """
    Attempt to parse a single JSON object from LLM response text.
    Handles prose wrapping and markdown code blocks.
    Returns the loaded dictionary, or None if no valid JSON object is found.
    """
    if not text:
        return None

    # 1. Look for markdown json blocks
    if "```" in text:
        try:
            parts = text.split("```")
            for part in parts:
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                try:
                    data = json.loads(part)
                    if isinstance(data, dict):
                        return data
                except json.JSONDecodeError:
                    continue
        except Exception:
            pass

    # 2. Try to parse the entire text as JSON
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
        
    # 3. Fallback: Find the first '{' and the last '}'
    start_idx = text.find('{')
    end_idx = text.rfind('}')
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = text[start_idx:end_idx+1]
        try:
            data = json.loads(json_str)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

    return None
