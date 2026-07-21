"""
Unit Tests for specialized agents (Layer 5)
"""
import pytest
from services.agent.tools.ticket_tool import CreateTicketTool
from services.agent.tools.hr_tool import HRTool
from services.agent.hr_agent import HRAgent
from services.agent.it_agent import ITAgent


@pytest.mark.asyncio
async def test_create_ticket_tool():
    tool = CreateTicketTool()
    assert tool.name == "create_it_ticket"
    assert "severity" in tool.parameters_schema["properties"]
    
    result = await tool.execute(
        tenant_id="tenant_1",
        user_id="user_1",
        issue_summary="Laptop won't boot",
        severity="high",
        category="hardware"
    )
    
    assert result["status"] == "created"
    assert result["severity"] == "high"
    assert result["category"] == "hardware"
    assert "ticket_id" in result


@pytest.mark.asyncio
async def test_hr_leave_tool_query():
    tool = HRTool()
    assert tool.name == "hr_manage_leaves"
    
    result = await tool.execute(
        tenant_id="tenant_1",
        user_id="default_user",
        action="query_balance"
    )
    
    assert result["status"] == "success"
    assert "balances" in result
    assert result["balances"]["casual"] == 12


@pytest.mark.asyncio
async def test_hr_leave_tool_submit_success():
    tool = HRTool()
    
    result = await tool.execute(
        tenant_id="tenant_1",
        user_id="default_user",
        action="submit_leave",
        leave_type="sick",
        start_date="2026-06-01",
        days=2
    )
    
    assert result["status"] == "approved"
    assert "approved and logged" in result["message"]
    # New balance should be 8 - 2 = 6
    assert result["updated_balances"]["sick"] == 6


@pytest.mark.asyncio
async def test_hr_leave_tool_submit_insufficient():
    tool = HRTool()
    
    result = await tool.execute(
        tenant_id="tenant_1",
        user_id="default_user",
        action="submit_leave",
        leave_type="casual",
        start_date="2026-06-01",
        days=50
    )
    
    assert result["status"] == "rejected"
    assert "Insufficient" in result["message"]


def test_agent_cluster_instantiation():
    hr = HRAgent()
    it = ITAgent()
    
    assert hr.agent_id == "hr_agent"
    assert "hr_manage_leaves" in hr.tools
    
    assert it.agent_id == "it_agent"
    assert "create_it_ticket" in it.tools
