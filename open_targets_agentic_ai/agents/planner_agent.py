# agents/planner_agent.py

import json
from core.schemas import Plan, PlanStep


PLANNER_PROMPT = """You are a biomedical research planner. Given a user query about diseases, targets, or drugs,
create a step-by-step research plan. Return ONLY a JSON array of steps, each with "step_id", "description", and optional "tool_name".

Valid tool_name values: "disease_tool", "drug_tool", "target_tool", or null for reasoning/response steps.

User query: {query}

Return JSON array only, no explanation:"""


class PlannerAgent:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def create_plan(self, user_query: str) -> Plan:
        if self.llm_client and self.llm_client.is_available():
            return self._create_plan_with_llm(user_query)
        return self._create_plan_rule_based(user_query)

    def _create_plan_with_llm(self, user_query: str) -> Plan:
        prompt = PLANNER_PROMPT.format(query=user_query)
        raw = self.llm_client.generate(prompt, temperature=0.1)

        try:
            # Extract JSON array from response
            start = raw.find("[")
            end = raw.rfind("]") + 1
            if start >= 0 and end > start:
                steps_data = json.loads(raw[start:end])
                steps = [
                    PlanStep(
                        step_id=s.get("step_id", i + 1),
                        description=s["description"],
                        tool_name=s.get("tool_name"),
                    )
                    for i, s in enumerate(steps_data)
                ]
                return Plan(objective=user_query, steps=steps)
        except (json.JSONDecodeError, KeyError):
            pass

        # Fallback on parse failure
        return self._create_plan_rule_based(user_query)

    def _create_plan_rule_based(self, user_query: str) -> Plan:
        steps = [
            PlanStep(step_id=1, description="Understand user biomedical intent"),
            PlanStep(
                step_id=2,
                description="Resolve entities (disease/drug/target) via Open Targets",
                tool_name="disease_tool",
            ),
            PlanStep(
                step_id=3,
                description="Retrieve associated targets and drugs",
                tool_name="drug_tool",
            ),
            PlanStep(
                step_id=4,
                description="Retrieve target pathways and associations",
                tool_name="target_tool",
            ),
            PlanStep(step_id=5, description="Reason over evidence and rank findings"),
            PlanStep(step_id=6, description="Generate final response"),
        ]
        return Plan(objective=user_query, steps=steps)
