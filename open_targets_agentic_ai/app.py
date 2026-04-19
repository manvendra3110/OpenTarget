# app.py

from config import (
    CACHE_DIR,
    LOG_DIR,
    MEMORY_DIR,
    GROQ_API_KEY,
    GROQ_MODEL,
    USE_LLM,
)
from core.utils import ensure_dirs
from core.llm_client import GroqClient
from agents.planner_agent import PlannerAgent
from agents.researcher_agent import ResearcherAgent
from agents.reasoning_agent import ReasoningAgent
from agents.response_agent import ResponseAgent
from agents.memory_agent import MemoryAgent
from tools.disease_tool import DiseaseTool
from tools.drug_tool import DrugTool
from tools.target_tool import TargetTool
from tools.validator_tool import ValidatorTool
from core.orchestrator import AgentOrchestrator


def main():
    ensure_dirs([CACHE_DIR, LOG_DIR, MEMORY_DIR])

    # LLM client (only when enabled and reachable)
    llm_client = None
    if USE_LLM:
        if not GROQ_API_KEY:
            print("[LLM] GROQ_API_KEY not set — falling back to rule-based agents")
        else:
            client = GroqClient(api_key=GROQ_API_KEY, model=GROQ_MODEL)
            if client.is_available():
                llm_client = client
                print(f"[LLM] Connected to Groq ({GROQ_MODEL})")
            else:
                print(
                    "[LLM] Groq API not reachable — falling back to rule-based agents"
                )

    # domain tools
    disease_tool = DiseaseTool()
    drug_tool = DrugTool()
    target_tool = TargetTool()
    validator_tool = ValidatorTool()

    # agents
    planner_agent = PlannerAgent(llm_client=llm_client)
    researcher_agent = ResearcherAgent(disease_tool, drug_tool, target_tool)
    reasoning_agent = ReasoningAgent(llm_client=llm_client)
    response_agent = ResponseAgent(llm_client=llm_client)
    memory_agent = MemoryAgent(MEMORY_DIR)

    # orchestrator
    orchestrator = AgentOrchestrator(
        planner_agent=planner_agent,
        researcher_agent=researcher_agent,
        reasoning_agent=reasoning_agent,
        response_agent=response_agent,
        memory_agent=memory_agent,
        validator_tool=validator_tool,
    )

    # input
    user_query = input("Enter your biomedical question: ")

    # run agentic pipeline
    state = orchestrator.run(user_query)

    # output
    print("\n" + "=" * 80)
    print("FINAL ANSWER")
    print("=" * 80)
    print(state.final_answer)

    print("\n" + "=" * 80)
    print("VALIDATION REPORT")
    print("=" * 80)
    print(state.validation_report)

    print("\n" + "=" * 80)
    print("REASONING TRACE")
    print("=" * 80)
    for step in state.reasoning_trace:
        print("-", step)


if __name__ == "__main__":
    main()
