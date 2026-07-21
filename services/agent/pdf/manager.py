import os
import json
import asyncio
import hashlib
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any

from .renderer import (
    render_policy_pdf, 
    render_payslip_pdf, 
    render_leave_receipt_pdf, 
    render_ticket_receipt_pdf, 
    render_asset_summary_pdf
)

class PDFManager:
    RETENTION_HOURS = 24
    PDF_STORAGE_DIR = Path(os.getenv("PDF_STORAGE_DIR", "/app/data/generated_pdfs"))
    
    file_registry: Dict[str, Dict[str, Any]] = {}
    
    @classmethod
    async def generate_pdf(cls, tool_name: str, structured_data: dict, tenant_id: str, user_id: str) -> str:
        # Create output dir if needed
        user_dir = cls.get_user_dir(tenant_id, user_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        
        # Compute content hash
        data_str = json.dumps(structured_data, sort_keys=True)
        content_hash = hashlib.sha256(data_str.encode()).hexdigest()[:16]
        
        # Check cache
        now = datetime.now(timezone.utc)
        for f_id, meta in cls.file_registry.items():
            if meta.get("tenant_id") == tenant_id and meta.get("user_id") == user_id:
                if meta.get("content_hash") == content_hash:
                    age_hours = (now - meta["created_at"]).total_seconds() / 3600
                    if age_hours < cls.RETENTION_HOURS:
                        print(f"Cache hit for PDF {f_id}")
                        return f_id
        
        # Determine renderer
        if tool_name == "policy_search":
            render_fn = render_policy_pdf
        elif tool_name == "payroll_check":
            render_fn = render_payslip_pdf
        elif tool_name in ("leave_assistant", "leave_submit"):
            render_fn = render_leave_receipt_pdf
        elif tool_name in ("create_it_ticket", "request_it_access"):
            render_fn = render_ticket_receipt_pdf
        elif tool_name == "check_it_asset":
            render_fn = render_asset_summary_pdf
        else:
            raise ValueError(f"Unknown tool name for PDF generation: {tool_name}")
            
        # Render async
        try:
            out_path = await asyncio.wait_for(
                asyncio.to_thread(render_fn, structured_data, str(user_dir)),
                timeout=10.0
            )
        except asyncio.TimeoutError:
            print(f"PDF generation timed out for {tool_name}")
            raise
            
        file_id = Path(out_path).stem
        
        cls.file_registry[file_id] = {
            "path": out_path,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "content_hash": content_hash,
            "created_at": now
        }
        
        return file_id

    @classmethod
    def get_user_dir(cls, tenant_id: str, user_id: str) -> Path:
        return cls.PDF_STORAGE_DIR / tenant_id / user_id

    @classmethod
    def get_pdf_path(cls, file_id: str, requesting_user_id: str, requesting_tenant_id: str) -> Path:
        meta = cls.file_registry.get(file_id)
        if meta:
            if meta["user_id"] != requesting_user_id or meta["tenant_id"] != requesting_tenant_id:
                raise PermissionError("Unauthorized to access this PDF")
            target_path = Path(meta["path"])
        else:
            target_path = cls.get_user_dir(requesting_tenant_id, requesting_user_id) / f"{file_id}.pdf"
            if not target_path.exists():
                raise KeyError(f"File {file_id} not found in registry or on disk")
        
        # Path traversal / commonpath check
        cls.PDF_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        if os.path.commonpath([str(target_path.resolve()), str(cls.PDF_STORAGE_DIR.resolve())]) != str(cls.PDF_STORAGE_DIR.resolve()):
            raise PermissionError("Path traversal attempt detected")
            
        return target_path

    @classmethod
    async def cleanup_expired(cls):
        now = datetime.now(timezone.utc)
        to_delete = []
        for f_id, meta in cls.file_registry.items():
            age_hours = (now - meta["created_at"]).total_seconds() / 3600
            if age_hours >= cls.RETENTION_HOURS:
                to_delete.append(f_id)
                
        for f_id in to_delete:
            meta = cls.file_registry.pop(f_id)
            try:
                os.remove(meta["path"])
            except OSError as e:
                print(f"Failed to delete {meta['path']}: {e}")
                
        if to_delete:
            print(f"Cleaned up {len(to_delete)} expired PDFs")
