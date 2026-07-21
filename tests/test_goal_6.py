import pytest
import asyncio
import time
from pathlib import Path
import PyPDF2
from fastapi.testclient import TestClient

from services.agent.main import app as agent_app
from services.agent.pdf.manager import PDFManager
from services.agent.pdf.templates import render_payslip_pdf

client = TestClient(agent_app)

# Dummy JWT token factory for testing
def create_mock_jwt(tenant_id: str, user_id: str):
    import os
    import jwt
    from datetime import datetime, timedelta
    SECRET_KEY = os.getenv("JWT_SECRET_KEY", "CHANGE-THIS-IN-PRODUCTION-use-a-256-bit-random-key")
    data = {"sub": "test", "tenant_id": tenant_id, "user_id": user_id, "exp": datetime.utcnow() + timedelta(days=1)}
    return jwt.encode(data, SECRET_KEY, algorithm="HS256")

@pytest.mark.asyncio
async def test_payslip_pdf_mapping():
    """Verify that structured_data values are correctly embedded in the generated PDF text."""
    data = {
        "full_name": "Test User",
        "month": "January 2026",
        "salary_band": "L3",
        "gross_salary": 50000,
        "deductions": {"Tax": 5000},
        "net_salary": 45000,
        "bank_account_last4": "1234"
    }
    file_path = await render_payslip_pdf(data)
    assert Path(file_path).exists()
    
    # Extract text and verify
    with open(file_path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        text = reader.pages[0].extract_text()
        
    assert "Test User" in text
    assert "January 2026" in text
    assert "45,000" in text
    Path(file_path).unlink()

@pytest.mark.asyncio
async def test_cache_reuse():
    """Test that requesting the same PDF data returns the same hash and avoids regeneration."""
    data = {"full_name": "Cache Test"}
    hash1 = PDFManager.compute_hash("payroll_check", data)
    
    file_path = await render_payslip_pdf(data)
    file_id = PDFManager.save_pdf("t1", "u1", hash1, file_path)
    
    assert file_id == hash1
    
    # Check cache
    cached_id = PDFManager.check_cache("t1", "u1", hash1)
    assert cached_id == hash1
    
    PDFManager.get_user_dir("t1", "u1").joinpath(f"{hash1}.pdf").unlink()

def test_cross_user_file_access():
    """Test that a user cannot download another user's PDF (403 Forbidden)."""
    # Create dummy PDF for user 1
    data = {"full_name": "Auth Test"}
    hash1 = PDFManager.compute_hash("payroll_check", data)
    user_dir = PDFManager.get_user_dir("t1", "u1")
    target = user_dir / f"{hash1}.pdf"
    target.touch()
    
    # Attempt to access as user 2
    token = create_mock_jwt("t1", "u2")
    resp = client.get(f"/files/pdf/{hash1}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    
    target.unlink()

@pytest.mark.asyncio
async def test_concurrency():
    """Concurrency test: 5 simultaneous PDF generations should not block."""
    data = {"full_name": "Concurrency"}
    start = time.time()
    
    # Run 5 in parallel
    tasks = [render_payslip_pdf(data) for _ in range(5)]
    results = await asyncio.gather(*tasks)
    
    duration = time.time() - start
    assert len(results) == 5
    for r in results:
        Path(r).unlink()
        
    # Generating 5 should be fast and not blocking sequentially (assuming asyncio.to_thread works)
    assert duration < 5.0 

def test_cleanup_job():
    """Test the cleanup job deletes expired files."""
    import time as real_time
    # Create an expired file
    data = {"full_name": "Cleanup Test"}
    hash1 = PDFManager.compute_hash("payroll_check", data)
    user_dir = PDFManager.get_user_dir("t1", "u1")
    target = user_dir / f"{hash1}.pdf"
    target.touch()
    
    # Backdate the file's modified time to 25 hours ago
    past_time = real_time.time() - (25 * 3600)
    import os
    os.utime(target, (past_time, past_time))
    
    # Run cleanup
    count = PDFManager.cleanup_old_pdfs()
    assert count >= 1
    assert not target.exists()
