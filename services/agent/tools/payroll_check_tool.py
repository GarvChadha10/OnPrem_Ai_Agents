import json
import os
from .base_tool import BaseTool
from services.data.user_resolver import UserResolver

class PayrollCheckTool(BaseTool):
    @property
    def name(self) -> str:
        return "payroll_check"

    @property
    def description(self) -> str:
        return "Retrieve payslip information. If the user asks for a specific employee's payslip (e.g., 'Carol's payroll'), you MUST provide that employee's name or ID in the target_user_identifier parameter. Never omit this parameter if someone else's payroll is requested. If the user explicitly asks for their own payslip, leave it empty."

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "target_user_identifier": {
                    "type": "string",
                    "description": "The employee name or ID whose payslip to retrieve. Leave empty to fetch the requesting user's own payslip."
                }
            },
            "required": []
        }

    async def execute(self, tenant_id: str, user_id: str, target_user_identifier: str = "", **kwargs) -> dict:
        resolver = UserResolver.instance()
        
        target_user_id = user_id
        if target_user_identifier:
            matches = resolver.search_users(target_user_identifier, tenant_id)
            if not matches:
                return {"message": f"No employee found matching '{target_user_identifier}'."}
            target_user_id = matches[0]["user_id"]
            
        if target_user_id != user_id:
            if not resolver.can_view_payroll_of(user_id, target_user_id):
                return {"message": "❌ Access denied. You can only view your own payslip. Payroll data for other employees requires L2 or higher access level."}
                
        payslips_dir = os.path.join(os.path.dirname(__file__), "../../../data/hr_data/payslips")
        payslip_path = os.path.join(payslips_dir, f"{target_user_id}.json")
        
        if not os.path.exists(payslip_path):
            return {"message": "Payslip not found for this employee."}
            
        try:
            with open(payslip_path, "r") as f:
                payslip = json.load(f)
        except Exception as e:
            return {"message": f"Error loading payslip: {e}"}
            
        history_lines = []
        for h in payslip.get("payslip_history", []):
            history_lines.append(f"  {h['month']}: ₹{h['net']:,}")
        history_str = "\n".join(history_lines)
        
        d = payslip.get("deductions", {})
        total_ded = d.get("pf", 0) + d.get("professional_tax", 0) + d.get("tds", 0)
        
        msg = f"""💼 Payslip — {payslip['full_name']} | {payslip['month']}

Salary Band: {payslip['salary_band']} | Cost Centre: {payslip['cost_centre']}
Gross Salary: ₹{payslip['gross_salary']:,}

Deductions:
  PF: ₹{d.get('pf', 0):,}
  Professional Tax: ₹{d.get('professional_tax', 0):,}
  TDS: ₹{d.get('tds', 0):,}
  Total Deductions: ₹{total_ded:,}

Net Salary: ₹{payslip['net_salary']:,}
Bank Account: XXXX-XXXX-{payslip.get('bank_account_last4', 'XXXX')}
Generated: {payslip.get('generated_on', 'Unknown')}

Recent History:
{history_str}"""
        
        # Derive values from payslip
        month_str = payslip.get("month", "Unknown Month")
        parts = month_str.split()
        month = parts[0] if parts else "Unknown"
        year = parts[1] if len(parts) > 1 else "2024"
        gross = payslip.get("gross_salary", 0)
        basic = gross * 0.4
        hra = gross * 0.3
        special = gross - basic - hra

        structured_data = {
            "type": "payslip",
            "full_name": payslip.get("full_name", "Unknown"),
            "month": month,
            "year": year,
            "designation": payslip.get("salary_band", "Employee"),
            "department": payslip.get("cost_centre", "General"),
            "basic_salary": float(basic),
            "allowances": {
                "HRA": float(hra),
                "Special Allowance": float(special)
            },
            "deductions": {k: float(v) for k, v in payslip.get("deductions", {}).items()},
            "gross_salary": float(gross),
            "net_salary": float(payslip.get("net_salary", 0)),
            "bank_account_last4": payslip.get("bank_account_last4", "XXXX")
        }

        return {
            "message": msg,
            "structured_data": structured_data
        }
