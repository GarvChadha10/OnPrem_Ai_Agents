#!/usr/bin/env python3
"""
Bootstrap script to ingest sample HR & IT knowledge base documents
into the Knowledge Service RAG database.
"""
import os
import sys
import httpx

KNOWLEDGE_SERVICE_URL = os.getenv("KNOWLEDGE_SERVICE_URL", "http://localhost:8004")
TENANT_ID = os.getenv("DEFAULT_TENANT_ID", "enterprise_corp")

SAMPLE_DOCS = [
    {
        "source": "leave_policy_2026.txt",
        "doc_type": "text",
        "text": (
            "Enterprise Corp Leave Policy (Effective 2026):\n"
            "1. Casual Leave (CL): All employees are eligible for 12 days of Casual Leave per calendar year. CL cannot be carried forward.\n"
            "2. Sick Leave (SL): Eligible for 8 days of Sick Leave. SL requires medical certificate submission if duration exceeds 3 consecutive days.\n"
            "3. Earned Leave (EL): Accrued at a rate of 1.6 days per month, up to 20 days per year. Unused EL can be carried forward up to a maximum of 45 days.\n"
            "4. Leave Approval Process: All leaves must be submitted via the HR portal or Assistant bot, and approved by the reporting manager at least 3 days in advance (except for emergencies/sick leave)."
        )
    },
    {
        "source": "onboarding_faq.txt",
        "doc_type": "text",
        "text": (
            "Enterprise Corp Onboarding FAQ:\n"
            "- Office Hours: Standard office hours are 9:00 AM to 6:00 PM, Monday through Friday, with a flexible core window of 10:00 AM to 4:00 PM.\n"
            "- Payroll Cycle: Salaries are credited on the last working day of each month.\n"
            "- Healthcare Benefits: Corporate health insurance covers the employee, spouse, and up to two dependent children. Coverage starts from Day 1."
        )
    },
    {
        "source": "it_troubleshooting_guide.txt",
        "doc_type": "text",
        "text": (
            "IT Helpdesk Troubleshooting Guide:\n"
            "- Password Reset: Go to selfservice.enterprisecorp.com to reset your password. Passwords expire every 90 days and must contain at least 12 characters, a number, and a special character.\n"
            "- VPN Access: Use Cisco AnyConnect VPN client. Set the server address to vpn.enterprisecorp.com and authenticate using corporate SSO and MFA.\n"
            "- Software Installation: All authorized software can be installed from the Software Center app on Windows or Self Service portal on macOS without requiring administrator privileges."
        )
    }
]


async def main():
    print(f"Connecting to Knowledge Service at {KNOWLEDGE_SERVICE_URL}...")
    
    async with httpx.AsyncClient() as client:
        # Check health
        try:
            resp = await client.get(f"{KNOWLEDGE_SERVICE_URL}/health", timeout=5.0)
            if resp.status_code == 200:
                print("Knowledge Service is active and reachable.")
            else:
                print(f"Error: Knowledge service returned status code {resp.status_code}")
                sys.exit(1)
        except Exception as e:
            print(f"Error connecting to Knowledge Service: {e}")
            print("Make sure the Knowledge service is running (e.g. via docker-compose).")
            sys.exit(1)

        # Ingest documents
        for doc in SAMPLE_DOCS:
            print(f"Ingesting {doc['source']}...")
            payload = {
                "text": doc["text"],
                "source": doc["source"],
                "tenant_id": TENANT_ID,
                "doc_type": doc["doc_type"],
                "metadata": {"category": "onboarding" if "faq" in doc["source"] else "policy"}
            }
            try:
                resp = await client.post(
                    f"{KNOWLEDGE_SERVICE_URL}/ingest/text",
                    json=payload,
                    timeout=30.0
                )
                if resp.status_code == 200:
                    data = resp.json()
                    print(f"Success! Ingested {data['chunks_ingested']} chunks.")
                else:
                    print(f"Failed to ingest: {resp.status_code} - {resp.text}")
            except Exception as e:
                print(f"Error during ingestion of {doc['source']}: {e}")

    print("\nBootstrapping knowledge database complete.")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
