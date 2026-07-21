import asyncio
import httpx
import os

async def main():
    async with httpx.AsyncClient() as client:
        resp = await client.post("http://localhost:8002/api/orchestrate", json={
            "session_id": "s123",
            "user_id": "u123",
            "channel": "web",
            "message": "I need the policy for work from home",
            "pdf_mode": True,
        }, headers={"Content-Type": "application/json"}, timeout=30.0)
        print("Status Code:", resp.status_code)
        print("Response:", resp.text)
        
asyncio.run(main())
