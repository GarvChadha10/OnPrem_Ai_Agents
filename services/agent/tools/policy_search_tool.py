import os
import httpx
import re
from .base_tool import BaseTool

KNOWLEDGE_URL = os.getenv("KNOWLEDGE_SERVICE_URL", "http://knowledge:8004")
DISAMBIGUATION_THRESHOLD = 0.10

class PolicySearchTool(BaseTool):
    @property
    def name(self) -> str:
        return "policy_search"

    @property
    def description(self) -> str:
        return "Search and retrieve HR policy information using the knowledge base. Use this for any question about company policies, rules, procedures, or guidelines — including POSH, leave rules, disciplinary procedures, WFH policy, performance reviews, data privacy, and any other HR topic."

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The policy question or topic to search for. Be specific. E.g., 'POSH reporting procedure', 'remote work eligibility criteria', 'disciplinary action steps'."
                }
            },
            "required": ["query"]
        }

    async def execute(self, tenant_id: str, user_id: str, query: str, **kwargs) -> dict:
        history = kwargs.get("history", [])
        
        # Bug Fix 3: Conversation context awareness for disambiguation
        if history:
            last_assistant_msg = next((m for m in reversed(history) if m.get("role") == "assistant"), None)
            if last_assistant_msg and "Did you mean:" in last_assistant_msg.get("content", ""):
                content = last_assistant_msg.get("content", "")
                options = {}
                for line in content.split("\n"):
                    match = re.match(r"^(\d+)\)\s+(.+)$", line.strip())
                    if match:
                        options[match.group(1)] = match.group(2).strip()
                
                user_q = (query + " " + kwargs.get("user_message", "")).lower()
                chosen_heading = None
                if "1" in user_q or "first" in user_q:
                    chosen_heading = options.get("1")
                elif "2" in user_q or "second" in user_q:
                    chosen_heading = options.get("2")
                
                if chosen_heading:
                    query = chosen_heading

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{KNOWLEDGE_URL}/retrieve",
                    json={
                        "query": query,
                        "tenant_id": tenant_id,
                        "top_k": 5,
                        "score_threshold": 0.55
                    },
                    timeout=10.0
                )
                
            if resp.status_code != 200:
                return {"message": "Failed to connect to the knowledge base. Please try again later."}
                
            data = resp.json()
            results = data.get("results", [])
            
            if not results:
                return {"message": f"No matching HR policy found for '{query}'. Please try rephrasing your question, or contact HR directly."}
                
            # Filter chunks dynamically: only keep chunks that are within 8% of the top score
            top_score = results[0]["score"]
            filtered_results = []
            for r in results:
                if top_score > 0 and (top_score - r["score"]) / top_score <= 0.08:
                    filtered_results.append(r)
                else:
                    break # results are sorted by score, so we can break early
            
            # Combine all filtered chunks and deduplicate by section
            heading = query
            content_blocks = []
            sources = set()
            seen_sections = set()
            for res in filtered_results:
                meta = res.get("metadata", {})
                doc_title = meta.get("doc_title", res.get("source", "HR Policy"))
                section_heading = meta.get("section_heading")
                
                # Dedup key
                sec_key = (doc_title, section_heading)
                if sec_key in seen_sections:
                    continue
                seen_sections.add(sec_key)
                
                sec_head = f"{doc_title} - {section_heading}" if section_heading else doc_title
                content_blocks.append(f"[{sec_head}]\n{res.get('content', '')}")
                sources.add(doc_title)
            
            content = "\n\n---\n\n".join(content_blocks)
            source_str = ", ".join(list(sources))

            msg = f"📋 Policy Information: \"{query}\"\n\n"
            msg += f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n{content}\n\n"
            msg += "─────────────────────────────\n"
            msg += f"Source: {source_str}\n"
            
            structured_data = {
                "type": "policy",
                "heading": heading,
                "content": content,
                "source_doc": source_str
            }
            
            return {
                "message": msg,
                "structured_data": structured_data
            }
            
        except Exception as e:
            return {"message": f"Error during policy search: {str(e)}"}
