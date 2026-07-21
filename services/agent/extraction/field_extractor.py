import json
import logging
from datetime import datetime
from typing import Dict, Any, List

from services.agent.json_utils import extract_json_object

logger = logging.getLogger(__name__)

async def extract_fields(
    llm, 
    schema: Dict[str, Any], 
    user_message: str, 
    conversation_history: List[Dict[str, str]], 
    already_known: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Uses the LLM to extract fields from the user message and history, merging them
    with `already_known` fields. Returns a merged dict.
    """
    today_str = datetime.today().strftime("%Y-%m-%d")
    
    sys_prompt = f"""You are a strict data extraction assistant.
Your job is to read the conversation and output ONLY a JSON object matching the provided schema.

Rules:
1. For free-text/factual fields (e.g. issue_summary, justification): only fill the field if the user has clearly stated it. If not stated, set it to null. Do not guess or hallucinate these values.
2. For classification fields (fields that have an enum AND a rubric in their description, like severity or urgency): you MUST classify them from the message content using the provided rubric. This is your job to classify the situation into one of the enum values based on the rubric.
3. Merge with already_known — if already_known has a non-null value for a field and the user has not contradicted it, keep the prior value.
4. You MUST return ONLY valid JSON and absolutely no other text.

Today's date is: {today_str}

SCHEMA:
{json.dumps(schema, indent=2)}

ALREADY KNOWN:
{json.dumps(already_known, indent=2)}
"""

    messages = llm.build_messages(
        system_prompt=sys_prompt,
        user_message=user_message,
        history=conversation_history[-10:] # last 10 messages for context
    )

    try:
        response = await llm.complete(messages, temperature=0.0)
        content = response.content.strip()
        data = extract_json_object(content)
        
        if not data:
            # Retry once with stricter instruction
            sys_prompt += "\n\nCRITICAL: YOU MUST OUTPUT ONLY VALID JSON. NO PROSE."
            messages = llm.build_messages(
                system_prompt=sys_prompt,
                user_message=user_message,
                history=conversation_history[-10:]
            )
            response = await llm.complete(messages, temperature=0.0)
            content = response.content.strip()
            data = extract_json_object(content)
            
        if not data:
            logger.error("[Extraction] Failed to parse JSON from LLM extraction output.")
            return already_known

        # Merge with already_known
        merged = dict(already_known)
        for k, v in data.items():
            if v is not None and v != "" and k in schema.get("properties", {}):
                merged[k] = v
                
        return merged
        
    except Exception as e:
        logger.error(f"[Extraction] Error during field extraction: {e}")
        return already_known
