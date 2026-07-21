"""
Orchestrator — Intent Classifier
Classifies user intent using a scalable Semantic Vector DB Pipeline + LLM fallback.
Implements 3-tier routing (Direct Hit, Fast Disambiguation, Full LLM Classification).
"""
import json
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))

from typing import List, Dict, Optional

from services.llm.factory import get_llm_provider
from services.orchestrator.intent.store import IntentStore

logger = logging.getLogger(__name__)

# Fallback definitions if Tier 3 is reached
INTENT_LABELS = [
    "hr_leave", "hr_profile", "hr_payroll", "hr_benefits", "hr_policy",
    "hr_complaint", "it_support", "knowledge_query", "small_talk",
    "escalation", "out_of_scope"
]

FULL_CLASSIFICATION_PROMPT = """You are an intent classification system for an enterprise AI assistant.
Classify the user's message into EXACTLY ONE of these intents:
{intent_labels}

IMPORTANT: Ignore social openers like 'Hi', 'Hello', 'Please', 'Can you'. Focus only on what the user is actually requesting. A message that starts with a greeting but contains a specific request should be classified by the request, not the greeting.

Recent conversation context (for reference only): {history_summary}

Respond ONLY with valid JSON in this exact format:
{{"intent": "<label>", "confidence": <0.0-1.0>, "reasoning": "<brief explanation>"}}

User message: {message}"""

DISAMBIGUATION_PROMPT = """The user said: '{query}'. Which of these three intents best matches: {intent_a}, {intent_b}, {intent_c}? 
IMPORTANT: Ignore social openers like 'Hi', 'Hello', 'Please', 'Can you'. Focus only on what the user is actually requesting. A message that starts with a greeting but contains a specific request should be classified by the request, not the greeting.
Reply with ONLY the intent name."""

def get_empirical_threshold() -> float:
    try:
        path = os.path.join(os.path.dirname(__file__), "../../../config/intent_threshold.txt")
        if os.path.exists(path):
            with open(path, "r") as f:
                return float(f.read().strip())
        else:
            from services.orchestrator.intent.store import IntentStore
            store = IntentStore.instance()
            if store.check_is_seeded():
                logger.warning("[IntentClassifier] Threshold file missing but DB is seeded. Recomputing threshold on the fly.")
                from services.orchestrator.intent.seed_intents import compute_empirical_threshold
                return compute_empirical_threshold()
    except Exception as e:
        logger.warning(f"[IntentClassifier] Failed to read or compute threshold: {e}")
    return 0.82 # safe default if file is missing

class IntentClassifier:
    def __init__(self):
        self.llm = get_llm_provider()
        self.store = IntentStore.instance()
        self.threshold = get_empirical_threshold()
        logger.info(f"Initialized IntentClassifier with Vector Threshold: {self.threshold:.4f}")

    def log_misclassification(self, user_id: str, query: str, routed_intent: str, feedback: str):
        """Log bad routing to SQLite for future YAML tuning."""
        import sqlite3
        db_path = os.path.join(os.path.dirname(__file__), "../../../data/logs.db")
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS misclassification_log 
                     (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, query TEXT, routed_intent TEXT, feedback TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
        c.execute("INSERT INTO misclassification_log (user_id, query, routed_intent, feedback) VALUES (?, ?, ?, ?)", 
                  (user_id, query, routed_intent, feedback))
        conn.commit()
        conn.close()
        logger.warning(f"Logged misclassification for query: '{query}' routed as '{routed_intent}'")

    async def _execute_json_llm(self, prompt: str) -> dict:
        messages = self.llm.build_messages(
            system_prompt="You are a precise intent classifier. Only output valid JSON.",
            user_message=prompt,
        )
        try:
            response = await self.llm.complete(messages, temperature=0.1, max_tokens=200)
            raw = response.content.strip()
            if "```" in raw:
                raw = raw.split("```")[1].strip()
                if raw.startswith("json"):
                    raw = raw[4:].strip()
            result = json.loads(raw)
            if result.get("intent") not in INTENT_LABELS:
                result["intent"] = "knowledge_query"
            return result
        except Exception as e:
            logger.error(f"[Classifier] Parse/LLM error: {e}")
            return {"intent": "knowledge_query", "confidence": 0.3, "reasoning": "error_fallback"}

    async def _execute_disambiguation_llm(self, query: str, top_candidates: List[str]) -> dict:
        prompt = DISAMBIGUATION_PROMPT.format(
            query=query, 
            intent_a=top_candidates[0], 
            intent_b=top_candidates[1], 
            intent_c=top_candidates[2]
        )
        messages = self.llm.build_messages(
            system_prompt="You are an intent routing assistant.",
            user_message=prompt
        )
        try:
            response = await self.llm.complete(messages, temperature=0.1, max_tokens=10)
            raw = response.content.strip().lower()
            # Clean punctuation
            raw = "".join(c for c in raw if c.isalnum() or c == '_')
            
            for candidate in top_candidates:
                if candidate in raw:
                    return {"intent": candidate, "confidence": 0.65, "reasoning": "Tier 2 Fast Disambiguation"}
            
            # Fallback if the LLM output was garbage
            return {"intent": top_candidates[0], "confidence": 0.55, "reasoning": "Tier 2 Default Fallback"}
        except Exception as e:
            logger.error(f"[Classifier] Tier 2 Error: {e}")
            return {"intent": top_candidates[0], "confidence": 0.55, "reasoning": "Tier 2 Error Fallback"}

    async def classify(self, message: str, history: Optional[List[Dict]] = None) -> dict:
        """
        Classify intent using 3-tier routing logic.
        """
        import asyncio
        # Step 1: Vector Search
        results = await asyncio.to_thread(self.store.search_intent, message, 3)
        
        if not results:
            logger.info("[Classifier] Tier 3: Vector search failed, falling back to full LLM.")
            
            history_summary = "None"
            if history:
                history_summary = " | ".join([m["content"] for m in history[-2:] if m["role"] == "user"])
                
            prompt = FULL_CLASSIFICATION_PROMPT.format(
                intent_labels=", ".join(INTENT_LABELS), 
                message=message,
                history_summary=history_summary
            )
            llm_res = await self._execute_json_llm(prompt)
            llm_res["intents"] = [llm_res.get("intent", "unknown")]
            return llm_res

        top_score = results[0]["score"]
        top_intent = results[0]["intent"]
        
        logger.info(f"[Classifier] Vector Top Match: {top_intent} (Score: {top_score:.4f})")

        # Tier 1: Direct Hit
        if top_score > self.threshold:
            logger.info("[Classifier] Tier 1: Direct Vector Hit.")
            return {"intent": top_intent, "intents": [top_intent], "confidence": top_score, "reasoning": "Tier 1 Exact Semantic Match"}

        # Step 4 Feature: Multi-intent support for compound queries
        if len(results) >= 2 and results[0]["score"] > 0.55 and results[1]["score"] > 0.55:
            logger.info(f"[Classifier] Multi-intent detected: {results[0]['intent']} & {results[1]['intent']}")
            return {
                "intent": results[0]["intent"],
                "intents": [results[0]["intent"], results[1]["intent"]],
                "confidence": results[0]["score"],
                "reasoning": "Tier 1/2 Multi-Intent Vector Hit"
            }
            
        # Tier 2: Disambiguation
        if 0.55 < top_score <= self.threshold:
            if len(results) >= 3:
                top_3 = [r["intent"] for r in results]
                logger.info(f"[Classifier] Tier 2: Disambiguation between {top_3}")
                res = await self._execute_disambiguation_llm(message, top_3)
                res["intents"] = [res.get("intent", "unknown")]
                return res
            else:
                logger.info("[Classifier] Tier 2: Not enough candidates, routing to top intent.")
                return {"intent": top_intent, "intents": [top_intent], "confidence": top_score, "reasoning": "Tier 2 Weak Match"}
                
        # Tier 3: Full LLM Classification
        logger.info("[Classifier] Tier 3: Poor semantic match, executing full LLM prompt.")
        history_summary = "None"
        if history:
            history_summary = " | ".join([m["content"] for m in history[-2:] if m["role"] == "user"])
            
        prompt = FULL_CLASSIFICATION_PROMPT.format(
            intent_labels=", ".join(INTENT_LABELS), 
            message=message,
            history_summary=history_summary
        )
        res = await self._execute_json_llm(prompt)
        res["intents"] = [res.get("intent", "unknown")]
        return res
