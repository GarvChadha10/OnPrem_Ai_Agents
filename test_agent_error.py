import asyncio
from services.agent.tools.policy_search_tool import PolicySearchTool

async def main():
    tool = PolicySearchTool()
    res = await tool.execute(tenant_id="enterprise_corp", user_id="u123", query="work from home")
    print(res)

asyncio.run(main())
