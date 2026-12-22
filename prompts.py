
# prompts.py
from typing import Dict, Any, List, Optional
import json

from langchain_core.messages import HumanMessage
from langgraph.graph import MessagesState


MAX_REPLANS = 2

AVAILABLE_AGENTS = ["research_agent", "data_analyst"]


class State(MessagesState):
    enabled_agents: Optional[List[str]]
    plan: Optional[Dict[str, Dict[str, Any]]]
    user_query: Optional[str]
    current_step: int
    replan_flag: Optional[bool]
    last_reason: Optional[str]
    replan_attempts: Optional[Dict[int, int]]
    agent_query: Optional[str]
    final_answer: Optional[str]


def get_agent_descriptions() -> Dict[str, Dict[str, Any]]:
    return {
        "research_agent": {
            "name": "Research Agent",
            "capability": (
                "Research public information using Tavily and retrieve "
                "relevant information from indexed PDF documents using "
                "Advanced RAG with CrossEncoder reranking."
            ),
            "use_when": (
                "Public information, current events, external facts, "
                "documentation, online sources, or information from "
                "indexed knowledge documents is needed"
            ),
            "limitations": (
                "Advanced RAG retrieves only from its indexed documents. "
                "Tavily is used for public web research."
            ),
            "output_format": (
                "Research findings, retrieved document evidence, "
                "and relevant public sources."
            ),
        },
        "data_analyst": {
            "name": "Data Analyst Agent",
            "capability": (
                "Analyze local CSV datasets, inspect files, execute Python "
                "and Bash, calculate statistics, and generate charts."
            ),
            "use_when": (
                "The user provides a dataset or requests data analysis, "
                "calculations, tables, graphs, or visualizations"
            ),
            "limitations": (
                "Works with files available inside its local workspace. "
                "It does not independently fetch public web information."
            ),
            "output_format": (
                "Analysis results, calculations, tables, chart paths, "
                "and explanations."
            ),
        },
    }


def _get_enabled_agents(state: State | None = None) -> List[str]:
    if not state:
        return AVAILABLE_AGENTS.copy()

    value = (
        state.get("enabled_agents")
        if hasattr(state, "get")
        else getattr(state, "enabled_agents", None)
    )

    if isinstance(value, list) and value:
        enabled = [agent for agent in value if agent in AVAILABLE_AGENTS]
        return enabled or AVAILABLE_AGENTS.copy()

    return AVAILABLE_AGENTS.copy()


def format_agent_list_for_planning(
    state: State | None = None
) -> str:
    descriptions = get_agent_descriptions()
    enabled_agents = _get_enabled_agents(state)

    lines = []

    for agent_name, details in descriptions.items():
        if agent_name in enabled_agents:
            lines.append(
                f"  • `{agent_name}` – {details['capability']}"
            )

    return "\n".join(lines)


def format_agent_guidelines_for_planning(
    state: State | None = None
) -> str:
    descriptions = get_agent_descriptions()
    enabled = set(_get_enabled_agents(state))
    guidelines = []

    if "research_agent" in enabled:
        guidelines.append(
            "- Use `research_agent` for "
            f"{descriptions['research_agent']['use_when'].lower()}."
        )

    if "data_analyst" in enabled:
        guidelines.append(
            "- Use `data_analyst` for "
            f"{descriptions['data_analyst']['use_when'].lower()}."
        )

    guidelines.append(
        "- If a request needs both public information and dataset "
        "analysis, use both agents in the appropriate order."
    )

    return "\n".join(guidelines)


def format_agent_guidelines_for_executor(
    state: State | None = None
) -> str:
    descriptions = get_agent_descriptions()
    enabled = set(_get_enabled_agents(state))
    guidelines = []

    for agent_name in AVAILABLE_AGENTS:
        if agent_name in enabled:
            details = descriptions[agent_name]
            guidelines.append(
                f'- Use "{agent_name}" when '
                f"{details['use_when'].lower()}."
            )

    return "\n".join(guidelines)


def plan_prompt(state: State) -> HumanMessage:
    replan_flag = state.get("replan_flag", False)

    messages = state.get("messages", [])
    default_query = messages[0].content if messages else ""

    user_query = state.get("user_query") or default_query
    prior_plan = state.get("plan") or {}
    replan_reason = state.get("last_reason", "")

    agent_list = format_agent_list_for_planning(state)
    agent_guidelines = format_agent_guidelines_for_planning(state)

    enabled_agents = _get_enabled_agents(state)
    planner_agent_enum = " | ".join(enabled_agents)

    prompt = f"""
You are the Planner in a multi-agent system.

Break the user's request into a sequence of numbered steps:
1, 2, 3, and so on.

There is no hard limit on step count, but keep the plan concise.
Each step must have one clear goal and use only one agent.

You may divide a complex request into smaller sub-queries.

IMPORTANT DATA ANALYST RULE:
- Keep all tasks involving the same local dataset in ONE data_analyst step.
- Combine data inspection, calculations, comparisons, and requested charts
  into that single step.
- Do not create separate data_analyst steps for analysis and visualization.
- Split tasks between agents only when they require genuinely different
  capabilities, such as local dataset analysis and research using web or indexed documents.

AVAILABLE AGENTS:

{agent_list}

Return ONLY valid JSON. Do not include Markdown or explanations.

Use this structure. Each agent field must contain
ONE exact agent name from AVAILABLE AGENTS:

{{
    "1": {{
        "agent": "research_agent",
        "action": "Specific public web research task"
    }},
    "2": {{
        "agent": "data_analyst",
        "action": "Specific local dataset analysis task"
    }}
}}

PLANNING REQUIREMENTS:
- First identify every distinct capability required by the user request.
- If a request needs BOTH indexed PDF evidence and public web research,
  assign ONE research_agent step. The Research Agent can invoke BOTH
  Advanced RAG and Tavily within that same step.
- Do not create separate research_agent steps just to use its different tools.

- If the request requires BOTH public web research AND local dataset
  analysis, you MUST create separate steps for BOTH agents.
- Assign public web research and indexed document retrieval to research_agent.
- Assign local dataset calculations, comparisons and charts only
  to data_analyst.
- Preserve the user's exact research topic, dataset requirements,
  calculations, comparisons and requested output formats in actions.
- Never replace specific user requirements with generic instructions.
- Each step's agent value must be exactly one available agent name.
- Do not use "research_agent | data_analyst" as an agent value.
- If only one capability is required, create only that agent's step.

GUIDELINES:

{agent_guidelines}

Rules:
- Use only the agents listed above.
- Do not invent additional agent names.
- Use research_agent for public web research and indexed document retrieval.
- Use data_analyst for local dataset analysis and chart generation.
- If the request only needs one agent, create one step.
- If both agents are needed, put them in a logical order.
"""

    if replan_flag:
        prompt += f"""

The current plan needs revision because:
{replan_reason}

Current plan:
{json.dumps(prior_plan, indent=2)}

When replanning:
- Focus on unblocking the workflow.
- Only modify steps that prevent progress.
- Prefer simple and achievable alternatives.
- Keep completed work in mind.
"""
    else:
        prompt += "\nGenerate a new plan from scratch."

    prompt += f'\n\nUser query: "{user_query}"'

    return HumanMessage(content=prompt)


def executor_prompt(state: State) -> HumanMessage:
    step = int(state.get("current_step", 1))
    latest_plan = state.get("plan") or {}
    plan_block = latest_plan.get(str(step), {})

    attempts = (
        state.get("replan_attempts", {}) or {}
    ).get(step, 0)

    executor_guidelines = format_agent_guidelines_for_executor(state)
    plan_agent = plan_block.get("agent", "research_agent")

    messages_tail = (state.get("messages") or [])[-4:]

    enabled_agents = _get_enabled_agents(state)
    allowed_destinations = enabled_agents + ["planner", "END"]

    executor_prompt_text = f"""
You are the Executor in a multi-agent workflow.

Available destinations:
{", ".join(allowed_destinations)}

Your responsibilities:
1. Decide whether the current plan needs revision.
2. Select the next agent.
3. Explain your decision in one sentence.
4. Write the exact standalone query for that agent.

AGENT GUIDELINES:

{executor_guidelines}

Current planned agent: {plan_agent}

After {MAX_REPLANS} failed replans for the same step, move forward.

If the workflow has completed all planned steps, choose END.

Return ONLY valid JSON:

{{
    "replan": false,
    "goto": "{plan_agent}",
    "reason": "One sentence explaining the decision",
    "query": "A clear standalone task for the selected agent"
}}

PRIORITIZE FORWARD PROGRESS:

1. Replan only if the current step is completely blocked.
2. If useful information was obtained, continue forward.
3. Set replan to true only if:
   - The step produced no useful information.
   - Remaining steps cannot obtain the missing information.
   - attempts < {MAX_REPLANS}.
4. When attempts reaches {MAX_REPLANS}, move forward.
5. Never choose an agent that is not enabled.
6. Never choose chart_generator, chart_summarizer, synthesizer,
   cortex_researcher, or any other unavailable agent.

DECIDE goto:

- If replan is true, choose "planner".
- If the current plan step is not complete, choose its assigned agent.
- If the current step has completed and another plan step exists,
  choose the next step's agent.
- If no plan steps remain, choose "END".

BUILD query:

Write a clear, standalone instruction for the selected agent.
Keep the user's original language where practical.

CONTEXT:

User query: {state.get("user_query")}
Current step: {step}
Current plan step: {plan_block}
Replan flag: {state.get("replan_flag")}
Replan attempts: {attempts}
Previous messages: {messages_tail}

Return only valid JSON.
"""

    return HumanMessage(content=executor_prompt_text)


def agent_system_prompt(suffix: str) -> str:
    return (
        "You are a helpful AI assistant collaborating with other assistants. "
        "Use the provided tools to make progress toward answering the question. "
        "If you cannot fully answer, another assistant may continue the work. "
        "Do not invent facts or claim actions you did not perform. "
        "When you have completed your assigned task, provide a clear result. "
        f"\n{suffix}"
    )
