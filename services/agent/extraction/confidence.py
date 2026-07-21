import logging

logger = logging.getLogger(__name__)

def flag_low_confidence(field_name: str, value: str, raw_message: str) -> bool:
    """
    Returns True if the extracted value should be treated as low confidence
    and require a clarifying question, rather than accepting it blindly.
    
    Used to catch ambiguous user inputs like "I need some time off" without
    specifying the exact leave type.
    """
    if not value or not raw_message:
        return False
        
    raw_lower = raw_message.lower()
    val_lower = str(value).lower()
    
    if field_name == "leave_type":
        # If LLM extracted a leave type but the user didn't explicitly say sick/casual/earned
        # or synonyms, flag it.
        explicit_hints = {
            "casual": ["casual", "personal", "vacation"],
            "sick": ["sick", "ill", "health", "doctor"],
            "earned": ["earned", "annual"]
        }
        hints = explicit_hints.get(val_lower, [])
        if not any(hint in raw_lower for hint in hints):
            return True
            
    return False
