# main.py
from __future__ import annotations
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv
from openai import OpenAI

from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
from langgraph.prebuilt import create_react_agent

from prompts import (
    State,
    MAX_REPLANS,
    AVAILABLE_AGENTS,
    plan_prompt,
    executor_prompt,
    agent_system_prompt,
)

from rag.lab4_cross_encoder import advanced_rag_search
from rag.user_documents import search_user_documents

from data_analyst_agent.coding_agent import coding_agent
from data_analyst_agent.tools import tools, WORKSPACE
from data_analyst_agent.tools_schemas import tools_schemas

# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

GROQ_BASE_URL = "https://api.groq.com/openai/v1"

if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY missing. Add it to the project .env file."
    )

WORKSPACE.mkdir(parents=True, exist_ok=True)

# Existing Data Analyst Agent Groq-compatible client
groq_client = OpenAI(
    api_key=GROQ_API_KEY,
    base_url=GROQ_BASE_URL,
)

# LangChain model for Planner, Executor and Web Researcher
reasoning_llm = ChatOpenAI(
    model=GROQ_MODEL,
    api_key=GROQ_API_KEY,
    base_url=GROQ_BASE_URL,
    temperature=0,
)


# ---------------------------------------------------------
# Dataset Preparation
# ---------------------------------------------------------

def prepare_dataset() -> None:
    print("\nDataset setup")
    print("Enter a CSV file path, or press Enter to continue without CSV.")

    source = input("CSV file path: ").strip()

    if not source:
        print("[Dataset] Continuing without a supplied CSV.")
        return

    source_path = Path(source).expanduser()

    if not source_path.is_absolute():
        source_path = Path.cwd() / source_path

    source_path = source_path.resolve()

    if not source_path.is_file():
        print(f"[Dataset] File not found: {source_path}")
        return

    if source_path.suffix.lower() != ".csv":
        print("[Dataset] Only CSV files are supported here.")
        return

    destination = WORKSPACE / "data.csv"

    try:
        shutil.copy2(source_path, destination)
        print(f"[Dataset] Copied to: {destination}")
    except OSError as exc:
        print(f"[Dataset] Could not copy file: {exc}")


# ---------------------------------------------------------
# JSON Parsing
# ---------------------------------------------------------

def parse_json_response(content: Any) -> Dict[str, Any]:
    if isinstance(content, list):
        content = "".join(
            item if isinstance(item, str) else str(item)
            for item in content
        )

    text = str(content).strip()

    # Remove optional Markdown code fences
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)

        if not match:
            raise ValueError(
                f"LLM did not return valid JSON:\n{text}"
            )

        result = json.loads(match.group(0))

    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object from the LLM.")

    return result


def message_text(message: Any) -> str:
    content = getattr(message, "content", "")

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        return "".join(
            item if isinstance(item, str) else str(item)
            for item in content
        )

    return str(content)


# ---------------------------------------------------------
# Planner Node
# ---------------------------------------------------------

def planner_node(state: State) -> Command:
    print("\n[Planner] Creating workflow plan...")

    llm_reply = reasoning_llm.invoke([plan_prompt(state)])
    parsed_plan = parse_json_response(llm_reply.content)

    print("\n[Planner] Generated Plan:")
    print(json.dumps(parsed_plan, indent=2, ensure_ascii=False))

    if not parsed_plan:
        raise ValueError("Planner returned an empty plan.")

    # Validate all planned agent names
    for step_number, step_data in parsed_plan.items():
        if not isinstance(step_data, dict):
            raise ValueError(
                f"Invalid plan definition at step {step_number}."
            )

        agent_name = step_data.get("agent")

        if agent_name not in AVAILABLE_AGENTS:
            raise ValueError(
                f"Planner selected unavailable agent: {agent_name}"
            )

    replan = state.get("replan_flag", False)

    messages = [
        HumanMessage(
            content=json.dumps(parsed_plan, indent=2),
            name="replan" if replan else "initial_plan",
        )
    ]

    return Command(
        update={
            "plan": parsed_plan,
            "messages": messages,
            "user_query": state.get("user_query")
            or message_text(state["messages"][0]),
            "current_step": (
                state.get("current_step", 1)
                if replan
                else 1
            ),
            "replan_flag": state.get("replan_flag", False),
            "last_reason": "",
            "enabled_agents": state.get("enabled_agents"),
        },
        goto="executor",
    )


# ---------------------------------------------------------
# Final Answer Collection
# ---------------------------------------------------------

def collect_final_answer(state: State) -> str:
    specialist_names = {"research_agent", "data_analyst"}
    latest_results = {}

    for message in state.get("messages", []):
        name = getattr(message, "name", None)
        if name in specialist_names:
            content = message_text(message).strip()
            if content:
                latest_results[name] = content

    if not latest_results:
        return "The workflow finished without a specialist result."

    return "\n\n".join(
        f"{name}:\n{content}"
        for name, content in latest_results.items()
    )


def executor_node(state: State) -> Command:
    plan = state.get("plan") or {}
    step = int(state.get("current_step", 1))

    # No planned step remains: finish without a synthesizer.
    if str(step) not in plan:
        answer = collect_final_answer(state)

        print("\n[Executor] All planned steps completed.")
        print("\n========== FINAL RESULT ==========\n")
        print(answer)

        return Command(
            update={
                "final_answer": answer,
            },
            goto=END,
        )

    # If the planner just revised the plan, execute its
    # selected agent once before asking the executor again.
    if state.get("replan_flag"):
        planned_agent = plan.get(str(step), {}).get("agent")

        if planned_agent not in AVAILABLE_AGENTS:
            raise ValueError(
                f"Invalid replanned agent: {planned_agent}"
            )

        planned_action = plan.get(str(step), {}).get("action", "")

        if not planned_action:
            raise ValueError(
                f"Replanned step {step} has no action."
            )

        print(f"[Executor] Replanned task: {planned_action}")

        return Command(
            update={
                "replan_flag": False,
                "current_step": step,
                "agent_query": planned_action,
            },
            goto=planned_agent,
        )

    # Dispatch the planned specialist directly.
    planned_agent = plan.get(str(step), {}).get("agent")
    planned_action = plan.get(str(step), {}).get("action", "")

    if not planned_action:
        raise ValueError(
            f"Planned step {step} has no action."
        )

    if planned_agent not in AVAILABLE_AGENTS:
        raise ValueError(
            f"Invalid planned agent: {planned_agent}"
        )

    print(
        f"[Executor] Direct dispatch to {planned_agent}: "
        f"{planned_action}"
    )

    return Command(
        update={
            "current_step": step + 1,
            "replan_flag": False,
            "agent_query": planned_action,
        },
        goto=planned_agent,
    )

    print(f"\n[Executor] Evaluating plan step {step}...")

    llm_reply = reasoning_llm.invoke(
        [executor_prompt(state)]
    )

    parsed = parse_json_response(llm_reply.content)

    replan = parsed.get("replan")
    goto = parsed.get("goto")
    reason = parsed.get("reason", "")
    query = parsed.get("query", "")

    if not isinstance(replan, bool):
        raise ValueError("Executor JSON must contain boolean 'replan'.")

    if not isinstance(goto, str):
        raise ValueError("Executor JSON must contain string 'goto'.")

    if goto not in AVAILABLE_AGENTS + ["planner", "END"]:
        raise ValueError(
            f"Executor selected unavailable destination: {goto}"
        )

    if goto == "planner" and not replan:
        raise ValueError(
            "Executor selected planner without requesting a replan."
        )

    updates: Dict[str, Any] = {
        "messages": [
            HumanMessage(
                content=json.dumps(parsed, indent=2),
                name="executor",
            )
        ],
        "last_reason": reason,
        "agent_query": query,
    }

    replans = dict(state.get("replan_attempts", {}) or {})
    step_replans = replans.get(step, 0)

    if replan:
        if step_replans < MAX_REPLANS:
            replans[step] = step_replans + 1

            updates.update({
                "replan_attempts": replans,
                "replan_flag": True,
                "current_step": step,
            })

            print(f"[Executor] Replanning step {step}: {reason}")

            return Command(
                update=updates,
                goto="planner",
            )

        # Replan limit reached: move forward.
        print(
            f"[Executor] Replan limit reached for step {step}. "
            "Moving forward."
        )

        next_step = step + 1
        next_agent = plan.get(str(next_step), {}).get("agent")

        updates["current_step"] = next_step
        updates["replan_flag"] = False

        if next_agent in AVAILABLE_AGENTS:
            return Command(
                update=updates,
                goto=next_agent,
            )

        updates["final_answer"] = collect_final_answer(state)

        return Command(
            update=updates,
            goto=END,
        )

    planned_agent = plan.get(str(step), {}).get("agent")

    updates["replan_flag"] = False

    if goto == "END":
        updates["final_answer"] = collect_final_answer(state)

        return Command(
            update=updates,
            goto=END,
        )

    if goto == "planner":
        raise ValueError(
            "Executor cannot route to planner unless replan is true."
        )

    if goto == planned_agent:
        updates["current_step"] = step + 1
    else:
        # Keep the current step if the executor chooses a different
        # enabled specialist to make progress.
        updates["current_step"] = step

    print(f"[Executor] Next agent: {goto}")
    print(f"[Executor] Reason: {reason}")

    return Command(
        update=updates,
        goto=goto,
    )


# ---------------------------------------------------------
# Research Agent
# ---------------------------------------------------------

if not os.getenv("TAVILY_API_KEY"):
    raise ValueError(
        "TAVILY_API_KEY missing. Add it to .env to enable Research Agent."
    )

research_llm = ChatOpenAI(
    model=GROQ_MODEL,
    api_key=GROQ_API_KEY,
    base_url=GROQ_BASE_URL,
    temperature=0,
    max_tokens=600,
)

# Tool 1: Public web research
tavily_tool = TavilySearch(max_results=3)


# Tool 2: Advanced RAG over indexed PDF documents
@tool
def advanced_rag_tool(
    query: str,
    generated_queries: list[str] | None = None,
) -> str:
    """Retrieve indexed PDF evidence using ChromaDB and CrossEncoder reranking.
    Use this tool for information contained in the indexed knowledge documents."""

    result = advanced_rag_search(
        query=query,
        generated_queries=generated_queries,
        top_k=2,
    )

    # Keep only the top 3 ranked results and limit context size.
    compact_results = {
        "query": result["query"],
        "retrieved_count": result["retrieved_count"],
        "results": [
            {
                "rank": item["rank"],
                "score": item["score"],
                "document": item["document"][:600],
            }
            for item in result["results"]
        ],
        "error": result["error"],
    }

    return json.dumps(compact_results, ensure_ascii=False)


# Tool 3: RAG over user-uploaded PDF documents
@tool
def user_documents_rag_tool(query: str) -> str:
    """Search user-uploaded and indexed PDF documents.
    Use this tool for questions about the user's own uploaded files."""

    result = search_user_documents(query=query, top_k=5)

    compact_results = {
        "query": result["query"],
        "retrieved_count": result.get("retrieved_count", 0),
        "results": [
            {
                "rank": item["rank"],
                "filename": item["filename"],
                "page": item["page"],
                "document": item["document"][:700],
            }
            for item in result.get("results", [])
        ],
        "error": result.get("error"),
    }

    return json.dumps(compact_results, ensure_ascii=False)


research_agent = create_react_agent(
    research_llm,
    tools=[
        tavily_tool,
        advanced_rag_tool,
        user_documents_rag_tool,
    ],
    prompt="""You are the Research Agent.

You have THREE research tools:

1. Tavily:
   Use for public web research, current information,
   external facts, documentation, and online sources.

2. Advanced RAG:
   Use for retrieving information from indexed PDF
   knowledge documents. It uses ChromaDB retrieval,
   query expansion when supplied, and CrossEncoder reranking.

3. User Documents RAG:
   Search PDFs uploaded by the user through the AURA interface.
   Use this tool for questions about their own uploaded documents.
   Cite the original filename and page number for retrieved evidence.

TOOL SELECTION RULES:

- Use Advanced RAG when the question concerns information
  in the indexed Microsoft Annual Report.
- Use User Documents RAG for questions about user-uploaded PDFs.
- Use Tavily when public or current online information is needed.
- Do not confuse user-uploaded documents with the Microsoft Annual Report.
- Use BOTH tools when indexed document evidence must be compared
  with external information.
- You may generate alternative search queries for Advanced RAG
  when they can improve document retrieval.
- Do not invent document contents, facts, or sources.
- Clearly distinguish indexed document evidence from web findings.
- Include source URLs for Tavily findings.
- Keep the final research report concise and relevant.
- Do not analyze local CSV files or execute code.
""",
)


def research_agent_node(state: State) -> Command:
    query = state.get("agent_query") or state.get("user_query") or ""

    print("\n[Research Agent] Starting research...")

    result = research_agent.invoke({
        "messages": [
            HumanMessage(content=query)
        ]
    })

    response = message_text(result["messages"][-1])

    return Command(
        update={
            "messages": [
                HumanMessage(
                    content=response,
                    name="research_agent",
                )
            ]
        },
        goto="executor",
    )


# ---------------------------------------------------------
# Data Analyst Agent
# ---------------------------------------------------------

DATA_ANALYST_SYSTEM_PROMPT = """
You are the Data Analyst Agent.

Your job is to analyze local datasets and produce accurate results.

You have access to the existing local tools:
- execute_code
- execute_bash
- list_directory
- read_file
- write_file
- replace_in_file
- search_file_content
- glob

Important rules:
1. Work inside the provided local workspace.
2. If data.csv exists, inspect it before analysis.
3. Use Python and pandas for data analysis when appropriate.
4. Use matplotlib when the user requests charts or graphs.
5. Save generated charts inside the workspace.
6. Do not claim a chart or file was created unless a tool confirms it.
7. Report important calculations and findings clearly.
8. Do not perform web research.
9. Do not invent dataset values.
10. Complete the assigned task and return the result.
"""


def data_analyst_node(state: State) -> Command:
    agent_query = state.get("agent_query") or state.get("user_query") or ""

    research_context = ""

    for message in reversed(state.get("messages", [])):
        if getattr(message, "name", None) == "research_agent":
            research_context = message_text(message).strip()
            break

    query = agent_query

    if research_context:
        query += (
            "\n\nResearch Agent Findings:\n"
            + research_context
            + "\n\nUse these research findings as the source for your analysis. "
            "Extract the FY2021 and FY2022 R&D expense figures. "
            "Calculate the absolute and percentage increase. "
            "Do not invent missing figures. The local CSV is unrelated unless "
            "it contains relevant Microsoft financial data."
        )

    print("\n[Data Analyst Agent] Starting dataset analysis...")

    messages, total_tokens = coding_agent(
        client=groq_client,
        query=query,
        tools=tools,
        tools_schemas=tools_schemas,
        max_steps=10,
        system=DATA_ANALYST_SYSTEM_PROMPT,
        model=GROQ_MODEL,
    )

    response = ""

    # Find the final assistant response, not an earlier tool call.
    for message in reversed(messages):
        if (
            message.get("role") == "assistant"
            and message.get("content")
            and not message.get("tool_calls")
        ):
            response = str(message["content"]).strip()
            break

    if not response:
        response = "Data Analyst Agent completed without a final text response."

    print(f"[Data Analyst Agent] Token usage estimate: {total_tokens}")

    return Command(
        update={
            "messages": [
                HumanMessage(
                    content=response,
                    name="data_analyst",
                )
            ]
        },
        goto="executor",
    )


# ---------------------------------------------------------
# Build LangGraph Workflow
# ---------------------------------------------------------

workflow = StateGraph(State)

workflow.add_node("planner", planner_node)
workflow.add_node("executor", executor_node)
workflow.add_node("research_agent", research_agent_node)
workflow.add_node("data_analyst", data_analyst_node)

workflow.add_edge(START, "planner")

graph = workflow.compile()


# ---------------------------------------------------------
# Run Workflow
# ---------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("              DATA ANALYST AGENT")
    print("          LANGGRAPH MULTI-AGENT WORKFLOW")
    print("=" * 60)

    prepare_dataset()

    print("\nEnter your task. Type 'exit' to quit.")

    while True:
        print("\nEnter your task (type END on a separate line to submit):")
        task_lines = []

        while True:
            try:
                line = input()
            except EOFError:
                print("\nExiting Data Analyst Agent.")
                return

            if line.strip().upper() == "END":
                break

            if not task_lines and line.strip().lower() in {"exit", "quit"}:
                print("Exiting Data Analyst Agent.")
                return

            task_lines.append(line)

        user_query = "\n".join(task_lines).strip()

        if not user_query:
            continue

        initial_state = {
            "messages": [
                HumanMessage(content=user_query)
            ],
            "user_query": user_query,
            "enabled_agents": AVAILABLE_AGENTS.copy(),
            "plan": {},
            "current_step": 1,
            "replan_flag": False,
            "last_reason": "",
            "replan_attempts": {},
            "agent_query": "",
            "final_answer": "",
        }

        try:
            result = graph.invoke(
                initial_state,
                config={"recursion_limit": 50},
            )

            final_answer = result.get("final_answer")

            if final_answer:
                print("\n========== WORKFLOW COMPLETED ==========")
                print(final_answer)
            else:
                print("\nWorkflow ended without a final answer.")

        except Exception as exc:
            print(
                f"\n[Workflow Error] {type(exc).__name__}: {exc}"
            )


if __name__ == "__main__":
    main()
