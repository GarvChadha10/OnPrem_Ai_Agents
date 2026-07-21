import pytest
import os
import json
import asyncio

from services.agent.tools.access_request_tool import RequestAccessTool
from services.data.user_resolver import UserResolver
from services.knowledge.ingestion.chunker import RecursiveTextChunker
from services.agent.pdf.renderer import render_ticket_receipt_pdf, render_asset_summary_pdf


@pytest.mark.asyncio
async def test_access_request_missing_justification():
    tool = RequestAccessTool()
    # Execute without justification
    result = await tool.execute(
        tenant_id="test_tenant",
        user_id="emp123",
        system_name="VPN",
        access_type="vpn",
        urgency="high"
        # Justification left as None
    )
    
    assert "message" in result
    assert "business justification" in result["message"]
    assert "status" not in result or result.get("status") != "created"


def test_portal_auto_provisioning():
    resolver = UserResolver.instance()
    
    # Create dummy asset file
    assets_dir = os.path.join(os.path.dirname(__file__), "../data/it_data/assets")
    os.makedirs(assets_dir, exist_ok=True)
    asset_path = os.path.join(assets_dir, "test_vpn_user.json")
    
    with open(asset_path, "w") as f:
        json.dump({"vpn_access": False, "full_name": "Test User"}, f)
        
    resolver.grant_it_access("test_vpn_user", "vpn", "Corporate VPN")
    
    with open(asset_path, "r") as f:
        data = json.load(f)
        assert data["vpn_access"] is True
        
    # Clean up
    if os.path.exists(asset_path):
        os.remove(asset_path)


def test_chunker_headers():
    chunker = RecursiveTextChunker(chunk_size=50) # small chunk size to force split
    text = "## Policy Section\n\nThis is the content of the policy section which is long enough to exceed."
    
    chunks = chunker.split(text)
    # The header "## Policy Section" should not be stranded as its own chunk
    for c in chunks:
        assert not chunker._is_stranded_header(c.content)


@pytest.mark.asyncio
async def test_pdf_generation_mapping():
    data = {
        "type": "it_access_request_receipt",
        "ticket_id": "TKT-123",
        "access_type": "vpn",
        "system_name": "VPN",
        "urgency": "high",
        "justification": "Need it"
    }
    
    out = None
    try:
        out = render_ticket_receipt_pdf(data, "/tmp")
        assert os.path.exists(out)
    finally:
        if out and os.path.exists(out):
            os.remove(out)
            
    asset_data = {
        "user_id": "emp123",
        "full_name": "Bob",
        "vpn_access": True,
        "assigned_hardware": [],
        "software_licenses": []
    }
    out2 = None
    try:
        out2 = render_asset_summary_pdf(asset_data, "/tmp")
        assert os.path.exists(out2)
    finally:
        if out2 and os.path.exists(out2):
            os.remove(out2)
