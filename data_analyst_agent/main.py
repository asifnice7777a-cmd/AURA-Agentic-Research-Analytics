# main.py
"""
Data Analyst Agent - Main Entry Point

Loads Groq configuration, connects local tools,
and runs the interactive terminal-based agent.
"""

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from coding_agent import coding_agent
from tools import tools
from tools_schemas import tools_schemas


BASE_DIR = Path(__file__).resolve().parent
WORKSPACE = BASE_DIR / "workspace"


def initialize_client():
    """Load environment variables and initialize Groq client."""

    load_dotenv(BASE_DIR / ".env")

    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY missing. Please configure it in .env"
        )

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
    )

    return client, model


def prepare_dataset():
    """Copy a user-provided CSV dataset into the agent workspace."""

    WORKSPACE.mkdir(parents=True, exist_ok=True)

    while True:
        csv_path = input(
            "\nEnter CSV file path (or press Enter to continue without dataset): "
        ).strip()

        if not csv_path:
            return None

        source = Path(csv_path).expanduser().resolve()

        if not source.is_file():
            print("[Error] File not found. Try again.")
            continue

        if source.suffix.lower() != ".csv":
            print("[Error] Please provide a CSV file.")
            continue

        destination = WORKSPACE / "data.csv"

        try:
            shutil.copy2(source, destination)
            print(f"[Dataset] Loaded: {destination}")
            return destination

        except Exception as error:
            print(f"[Error] Could not copy dataset: {error}")


def main():
    """Start the interactive Data Analyst Agent."""

    print("=" * 55)
    print("       DATA ANALYST CODING AGENT")
    print("=" * 55)

    try:
        client, model = initialize_client()

        print(f"[Config] Groq model: {model}")
        print(f"[Config] Workspace: {WORKSPACE}")

        dataset = prepare_dataset()

        if dataset:
            print("[Dataset] Ready for analysis.")
        else:
            print("[Dataset] No dataset selected.")

        messages = []

        print("\nAgent ready.")
        print("Enter your questions below.")
        print("Type 'exit' or 'quit' to stop.")

        while True:
            query = input("\nYou: ").strip()

            if query.lower() in ("exit", "quit"):
                print("\n[Agent] Session ended.")
                break

            if not query:
                continue

            try:
                messages, total_tokens = coding_agent(
                    client=client,
                    query=query,
                    tools=tools,
                    tools_schemas=tools_schemas,
                    max_steps=10,
                    messages=messages,
                    model=model,
                )

                print(f"\n[Usage] Total tokens this query: {total_tokens}")

            except Exception as error:
                print(f"\n[Error] Agent execution failed: {error}")

    except Exception as error:
        print(f"\n[Startup Error] {error}")


if __name__ == "__main__":
    main()
