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
    async with httpx.AsyncClient() as client:
        resp = await client.post("http://localhost:8003/execute", json=payload, headers={"X-API-Key": "change-this-to-a-random-secret-key"}, timeout=30.0)
        print("Status Code:", resp.status_code)
        print("Response:", resp.text)

asyncio.run(main())
