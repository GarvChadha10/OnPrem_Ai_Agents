import asyncio
import httpx
import os

async def main():
    payload = {
        "agent_id": "hr_agent",
        "tenant_id": "enterprise_corp",
        "user_id": "u123",
        "session_id": "s123",
        "user_message": "What is the policy for work from home?",
        "history": [],
        "context": "",
        "user_preferences": {},
        "intents": ["hr_policy"],
        "pdf_mode": False,
    }
    # Run the query through the orchestrator to simulate the exact user flow
    async with httpx.AsyncClient() as client:
        resp = await client.post("http://localhost:8002/api/v1/chat", json={
            "session_id": "s123",
            "message": "What is the policy for work from home?",
            "tenant_id": "enterprise_corp"
        }, headers={"Content-Type": "application/json"}, timeout=30.0)
        print("Status Code:", resp.status_code)
        
asyncio.run(main())
