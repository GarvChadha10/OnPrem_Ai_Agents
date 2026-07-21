import json
import os
from .base_tool import BaseTool
from services.data.user_resolver import UserResolver

class BenefitsCheckTool(BaseTool):
    @property
    def name(self) -> str:
        return "benefits_check"

    @property
    def description(self) -> str:
        return "Show the user their complete benefits package including health insurance, leave quota, allowances, and perks. Always fetch the requesting user's own benefits."

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "required": []
        }

    async def execute(self, tenant_id: str, user_id: str, **kwargs) -> dict:
        resolver = UserResolver.instance()
        user = resolver.get_user(user_id)
        if not user:
            return {"message": "User profile not found."}
            
        role = user.get("role")
        access_level = resolver.get_access_level(user_id)
        role_config = resolver.get_role_config(role)
        display_name = role_config.get("display_name", role) if role_config else role
        
        benefits_file = os.path.join(os.path.dirname(__file__), "../../../data/hr_data/benefits.json")
        try:
            with open(benefits_file, "r") as f:
                benefits_data = json.load(f)
        except Exception as e:
            return {"message": "Error loading benefits data."}
            
        role_benefits = benefits_data.get("benefits_by_role", {}).get(role, {})
        level_benefits = benefits_data.get("benefits_by_level", {}).get(access_level, {})
        
        # Merge
        b = {**level_benefits, **role_benefits}
        
        health = b.get("health_insurance", {})
        pf = b.get("provident_fund", {})
        stock = b.get("stock_options", {})
        
        balances = user.get("leave_balance", {"casual": 0, "sick": 0, "earned": 0})
        
        msg = f"""🎁 Benefits Package — {user['full_name']} ({display_name}, {access_level})

Health & Insurance:
  Provider: {health.get('provider', 'N/A')}
  Coverage: ₹{health.get('coverage_amount', 0):,}
  Family Coverage: {'Yes' if health.get('family_covered') else 'No'}

Financial Benefits:
  Provident Fund: {pf.get('employer_contribution_pct', 0)}% employer contribution
  Meal Allowance: ₹{b.get('meal_allowance_monthly', 0)}/month
  Travel Allowance: ₹{b.get('travel_allowance_monthly', 0)}/month

Leave Entitlements:
  Annual Leave Quota: {b.get('annual_leave_quota', 0)} days
  Current Balance: Casual {balances.get('casual', 0)} | Sick {balances.get('sick', 0)} | Earned {balances.get('earned', 0)}

Growth & Learning:
  Annual Learning Budget: ₹{b.get('learning_budget_annual', 0):,}
  Laptop Refresh Cycle: Every {b.get('laptop_refresh_cycle_years', 0)} years

Work Flexibility:
  Work From Home: {'Eligible' if b.get('flexible_working') else 'Not eligible'}
  Stock Options: {'Yes, ' + stock.get('amount', '') if stock.get('eligible') else 'No'}"""

        return {"message": msg}
