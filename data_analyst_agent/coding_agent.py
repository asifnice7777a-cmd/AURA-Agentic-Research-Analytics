# coding_agent

"""
Data Analyst Coding Agent
Adapted from the original DeepLearning.AI Coding Agent lesson.

Workflow:
User Query -> Groq LLM -> Tool Execution -> Tool Result -> Groq LLM
"""

import json
import re
import time
from typing import Optional

from .tools import execute_tool as dispatch_tool


SYSTEM_PROMPT = """
You are an expert Data Analyst Coding Agent.

Your task is to answer user questions by analyzing datasets using the
available tools.

Workflow:
1. Understand the user's analytical request.
2. Inspect the available dataset when necessary.
3. Write and execute Python code using execute_code.
4. Use pandas, numpy, matplotlib, and other available Python libraries.
5. Inspect tool results before drawing conclusions.
6. Provide a clear, accurate answer supported by the analysis.

Important rules:
- The dataset is available inside the workspace.
- Use execute_code with pandas to inspect and analyze CSV datasets.
- Create visualizations with matplotlib when they help answer the user's question.
- Choose an appropriate chart type and include a meaningful title and labeled axes.
- For charts, use matplotlib and do not call plt.show(); figures are saved automatically as PNG files by execute_code.
- After creating a chart, inspect the tool result metadata and report the exact generated PNG file path to the user.
- Do not claim a chart was generated unless the tool result confirms its image path.
- Do not create charts when the user only needs a simple factual answer.
- Do not use read_file to read the contents of large CSV datasets.
- When calling tools, always provide arguments as valid JSON.
- Call one tool at a time.
- Do not invent results or statistics.
- Explain important findings clearly.
- If a tool fails, inspect the error and try an appropriate correction.
- Do not claim that an operation succeeded unless the tool confirms it.
"""


TOKEN_LIMIT = 6000
COMPRESS_THRESHOLD = 0.50
MAX_TOOL_RESULT_CHARS = 4000

def create_completion_with_retry(client, **kwargs):
    """Retry Groq rate-limit responses using the suggested wait time."""

    for attempt in range(4):
        try:
            return client.chat.completions.create(**kwargs)

        except Exception as error:
            error_text = str(error)
            is_rate_limit = (
                "429" in error_text
                or "rate_limit" in error_text.lower()
                or type(error).__name__ == "RateLimitError"
            )

            if not is_rate_limit or attempt == 3:
                raise

            match = re.search(
                r"try again in ([0-9]*\.?[0-9]+)\s*(ms|milliseconds|s|seconds)",
                error_text,
                re.IGNORECASE,
            )

            if match:
                wait = float(match.group(1))
                if match.group(2).lower() in ("ms", "milliseconds"):
                    wait /= 1000
            else:
                wait = 1.0

            wait = min(max(wait, 0.5), 10.0)

            print(
                f"[Agent] Groq rate limit. "
                f"Retry {attempt + 1}/3 after {wait:.2f}s..."
            )
            time.sleep(wait)



def estimate_tokens(messages):
    """Approximate token count for conversation history."""
    return sum(len(str(message)) for message in messages) // 4


def compress_messages(client, model, messages):
    """Compress older conversation history locally without another API call."""

    summary_parts = []

    for message in messages:
        role = message.get("role", "unknown")

        if role == "assistant":
            tool_calls = message.get("tool_calls", [])
            if tool_calls:
                names = [
                    call.get("function", {}).get("name", "unknown")
                    for call in tool_calls
                ]
                summary_parts.append(
                    "Previously executed tool calls: " + ", ".join(names)
                )

            content = message.get("content")
            if content:
                summary_parts.append("Assistant: " + str(content)[:1500])

        elif role == "user":
            content = message.get("content")
            if content:
                summary_parts.append("User: " + str(content)[:1500])

        elif role == "tool":
            content = message.get("content")
            if content:
                summary_parts.append(
                    "Tool result: " + str(content)[:MAX_TOOL_RESULT_CHARS]
                )

    summary = "\\n".join(summary_parts)

    return [{
        "role": "user",
        "content": (
            "Local summary of earlier conversation history. "
            "Use these results as context and do not repeat completed work:\\n"
            + summary
        ),
    }]


def maybe_compress_messages(
    client, model, messages, system=None, tools_schemas=None
):
    """Compress older complete conversation turns within the request budget."""

    context = list(messages)

    if system:
        context.append({"role": "system", "content": system})

    if tools_schemas:
        context.append({
            "role": "system",
            "content": json.dumps(tools_schemas, ensure_ascii=False, default=str),
        })

    if estimate_tokens(context) < TOKEN_LIMIT * COMPRESS_THRESHOLD:
        return messages

    print("\\n[Agent] Compressing conversation history...")

    # Find boundaries only after all pending tool calls have results.
    split_index = None
    pending_tool_ids = set()

    for index, message in enumerate(messages):
        role = message.get("role")

        if role == "assistant":
            for call in message.get("tool_calls", []):
                call_id = call.get("id")
                if call_id:
                    pending_tool_ids.add(call_id)

        elif role == "tool":
            tool_call_id = message.get("tool_call_id")
            if tool_call_id:
                pending_tool_ids.discard(tool_call_id)

            if not pending_tool_ids and index < len(messages) - 1:
                candidate = index + 1
                recent_messages = messages[candidate:]

                if estimate_tokens(recent_messages) <= 3000:
                    split_index = candidate
                    break

    if split_index is None:
        print("[Agent] No complete tool-call boundary available for compression.")
        return messages

    older_messages = messages[:split_index]
    recent_messages = messages[split_index:]

    compressed = compress_messages(client, model, older_messages)

    return compressed + recent_messages


def execute_tool(name, arguments, tools):
    """Execute a requested agent tool through the local dispatcher."""

    try:
        result, metadata = dispatch_tool(name, arguments, tools)

        if metadata:
            return {
                "result": result,
                "metadata": metadata,
            }

        return result

    except Exception as error:
        return {
            "error": str(error),
            "tool": name,
        }


def coding_agent(
    client,
    query,
    tools,
    tools_schemas,
    max_steps=10,
    system=None,
    messages=None,
    model="openai/gpt-oss-120b",
):
    """
    Iterative Data Analyst Agent.

    Workflow:
    User query -> LLM -> Python tool -> Tool result -> LLM.
    """

    if messages is None:
        messages = []

    if system is None:
        system = SYSTEM_PROMPT

    messages.append({
        "role": "user",
        "content": query,
    })

    total_tokens = 0

    for step in range(max_steps):

        messages = maybe_compress_messages(
            client,
            model,
            messages,
            system,
            tools_schemas,
        )

        print(f"\n[Agent] Step {step + 1}/{max_steps}")

        try:
            response = create_completion_with_retry(client,
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    *messages,
                ],
                tools=tools_schemas,
                tool_choice="auto",
                parallel_tool_calls=False,
            )
        except Exception as error:
            error_text = str(error)
            print(f"\n[Agent] Groq API Error: {type(error).__name__}")
            print(f"[Agent] Error details: {error}")

            if "Failed to parse tool call arguments as JSON" not in error_text:
                raise

            print("[Agent] Retrying once with JSON tool-call instructions.")

            retry_messages = [
                {
                    "role": "system",
                    "content": (
                        system
                        + "\nEvery tool call argument MUST be a valid JSON object. "
                        "Use double quotes. Do not output malformed JSON."
                    ),
                },
                *messages,
            ]

            try:
                response = create_completion_with_retry(client,
                    model=model,
                    messages=retry_messages,
                    tools=tools_schemas,
                    tool_choice="auto",
                    parallel_tool_calls=False,
                )
            except Exception as retry_error:
                print(f"[Agent] Retry failed: {retry_error}")
                raise

        if response.usage:
            total_tokens += response.usage.total_tokens

        assistant_message = response.choices[0].message

        # Validate tool arguments before adding the assistant message
        # to history. Invalid JSON can make the next Groq request fail.
        invalid_tool_call = False

        if assistant_message.tool_calls:
            for tool_call in assistant_message.tool_calls:
                try:
                    json.loads(tool_call.function.arguments)
                except (json.JSONDecodeError, TypeError):
                    invalid_tool_call = True
                    break

        if invalid_tool_call:
            print("[Agent] Invalid tool-call JSON. Requesting correction.")
            messages.append({
                "role": "user",
                "content": (
                    "Your previous tool call contained invalid JSON arguments. "
                    "Do not repeat that malformed call. Generate a new tool "
                    "call with valid JSON arguments, one tool at a time."
                ),
            })
            continue

        assistant_data = assistant_message.model_dump(
            exclude_none=True
        )

        messages.append(assistant_data)

        if not assistant_message.tool_calls:
            final_answer = assistant_message.content or ""

            print("\n[Agent] Final Answer:\n")
            print(final_answer)

            return messages, total_tokens

        for tool_call in assistant_message.tool_calls:

            tool_name = tool_call.function.name
            tool_arguments = tool_call.function.arguments

            print(f"\n[Tool] Executing: {tool_name}")

            result = execute_tool(
                tool_name,
                tool_arguments,
                tools,
            )

            result_text = json.dumps(
                result,
                ensure_ascii=False,
                default=str,
            )

            if len(result_text) > MAX_TOOL_RESULT_CHARS:
                result_text = json.dumps({
                    "truncated": True,
                    "preview": result_text[:MAX_TOOL_RESULT_CHARS],
                    "note": "Tool output exceeded the context limit.",
                }, ensure_ascii=False)

            print("[Tool] Execution completed.")

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result_text,
            })

    print("\n[Agent] Maximum steps reached.")

    return messages, total_tokens
