# core/orchestrator.py

from core.schemas import AgentState


class AgentOrchestrator:
    def __init__(
        self,
        planner_agent,
        researcher_agent,
        reasoning_agent,
        response_agent,
        memory_agent,
        validator_tool,
    ):
        self.planner_agent = planner_agent
        self.researcher_agent = researcher_agent
        self.reasoning_agent = reasoning_agent
        self.response_agent = response_agent
        self.memory_agent = memory_agent
        self.validator_tool = validator_tool

    def run(self, user_query: str):
        state = AgentState(query=user_query)

        # Step 1: plan
        state.plan = self.planner_agent.create_plan(user_query)
        print(f"[Planner] Created plan with {len(state.plan.steps)} steps")

        # Step 2: retrieve memory
        previous_context = self.memory_agent.retrieve_similar_context(user_query)
        if previous_context:
            print(
                f"[Memory] Retrieved {len(previous_context)} relevant prior interaction(s)"
            )
        else:
            print("[Memory] No relevant prior interactions found")

        # Step 3: gather evidence from Open Targets domain tools
        print("[Researcher] Gathering evidence from Open Targets...")
        evidence_items = self.researcher_agent.gather_evidence(user_query)
        state.retrieved_data.extend(evidence_items)
        print(f"[Researcher] Collected {len(state.retrieved_data)} evidence items")

        # Step 4: integrate evidence
        integrated_context = self.reasoning_agent.integrate_evidence(
            state.retrieved_data
        )
        integrated_context["memory_context"] = previous_context
        state.integrated_context = integrated_context

        # Step 5: reasoning
        print("[Reasoning] Analyzing evidence...")
        reasoning_output = self.reasoning_agent.reason(integrated_context)
        state.reasoning_trace = reasoning_output["reasoning_trace"]

        # Step 6: response generation
        print("[Response] Generating answer...")
        state.final_answer = self.response_agent.generate_response(
            user_query, integrated_context, reasoning_output
        )

        # Step 7: validation
        state.validation_report = self.validator_tool.validate_answer(
            state.final_answer, state.retrieved_data
        )

        # Step 8: save memory
        self.memory_agent.save_interaction(state)

        return state
