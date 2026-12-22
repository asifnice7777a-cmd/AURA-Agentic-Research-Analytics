# AURA: Agentic Unified Research & Analytics

AURA is a full-stack multi-agent application that combines web research, retrieval-augmented generation (RAG) over PDF documents, and LLM-driven data analysis. A LangGraph workflow plans each request and dispatches it to specialist agents, exposed through a FastAPI backend and a Next.js web interface.

> **Status:** working prototype for local, single-user use. The Data Analyst agent executes model-generated code **without a sandbox**. Read [Security](#security) before running it.

## Contents

- [Motivation](#motivation)
- [Key features](#key-features)
- [Architecture](#architecture)
- [Agent workflow](#agent-workflow)
- [RAG pipeline](#rag-pipeline)
- [Data Analyst execution and charts](#data-analyst-execution-and-charts)
- [Frontend](#frontend)
- [Document and dataset uploads](#document-and-dataset-uploads)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Usage](#usage)
- [API reference](#api-reference)
- [Security](#security)
- [Limitations](#limitations)
- [Project status](#project-status)
- [Future improvements](#future-improvements)
- [Conclusion](#conclusion)

## Motivation

Analytical questions often span more than one kind of source: current information on the web, passages buried in long PDF reports and figures in a spreadsheet. Answering them usually means moving between a search engine, a document reader and a notebook, then carrying results across by hand.

AURA brings these into one workflow. A planner breaks a request into steps, specialist agents handle retrieval or computation, and findings from the research step can be passed to the analysis step. The project is also a compact reference for how agent orchestration, two styles of RAG and tool-calling code execution fit together in a full-stack application.

## Key features

**Plan-and-execute orchestration.** A planner converts the request into a JSON plan, and an executor dispatches each step to a specialist agent through LangGraph `Command` routing.

**Three research sources in one agent.** The Research Agent chooses between public web search, an indexed annual report and the user's uploaded PDFs, and can use more than one in a single step.

**Two-stage retrieval.** The report pipeline follows vector search with cross-encoder scoring of each query and passage pair.

**Iterative data analysis.** The analyst writes code, reads the tool result and corrects itself over up to 10 model turns.

**Charts returned to the browser.** The API detects new or modified PNG files after a run and returns their URLs.

### Summary

| Area | What is implemented |
| --- | --- |
| Orchestration | LLM planner and deterministic step executor built on a LangGraph `StateGraph` |
| Web research | Tavily search (up to 3 results per call) |
| Report RAG | Retrieval and cross-encoder reranking over a configured annual report PDF, with optional query expansion |
| User document RAG | Upload, index, search and delete PDFs in a persistent ChromaDB collection; results carry filename and page |
| Data analysis | Tool-calling loop with Python execution, shell commands and workspace file tools |
| Charts | Matplotlib figures saved as PNG and displayed in the web UI |
| Uploads | PDF, CSV and XLSX, up to 25 MB per file |

## Demo

Screenshots and a demo video have not been added yet.

<!--
Add images under docs/screenshots/ and replace this comment:
![Home screen](docs/screenshots/home.png)
![Data analysis with a generated chart](docs/screenshots/analysis.png)
![Uploaded files](docs/screenshots/files.png)
-->

## Architecture

```mermaid
flowchart TB
    UI["Next.js web UI"] -->|REST| API["FastAPI (api.py)"]
    CLI["Terminal (main.py)"] --> P

    subgraph Graph["LangGraph workflow"]
        P["Planner"] --> E["Executor"]
        E --> R["Research Agent"]
        E --> D["Data Analyst"]
        R --> E
        D --> E
        E --> Z(["End"])
    end

    API -->|"POST /api/runs"| P

    R --> T["Tavily search"]
    R --> RR["Report RAG"]
    R --> UR["User document RAG"]
    D --> WS[("Analyst workspace<br/>data.csv, charts")]

    RR --> M[("In-memory ChromaDB")]
    UR --> PDB[("Persistent ChromaDB")]

    API -->|"PDF upload"| PDB
    API -->|"CSV / XLSX upload"| WS
    API -->|"serves /api/charts"| WS

    P -.-> LLM["Groq API"]
    R -.-> LLM
    D -.-> LLM
```

## Agent workflow

### Planner

The planner asks the model for a numbered JSON plan in which each step names one agent and one action. The output is parsed and every agent name is validated against the registered agents.

### Executor

The executor walks the plan in order, sends each step's action to its agent, and ends the run when no steps remain. Dispatch is deterministic and makes no model call.

`main.py` also contains LLM-based step evaluation and replanning logic, and `prompts.py` contains its prompt. This code sits after an unconditional `return`, so **it does not currently run**.

### Research Agent

A ReAct agent (`create_react_agent`) with three tools:

| Tool | Source | Returned to the model |
| --- | --- | --- |
| Tavily search | Public web | Up to 3 results |
| `advanced_rag_tool` | Indexed annual report | Up to 2 reranked passages, 600 characters each |
| `user_documents_rag_tool` | Uploaded PDFs | Up to 5 passages, 700 characters each, with filename and page |

Its prompt instructs it to cite URLs for web findings and filename and page for uploaded documents. Citations are not programmatically verified.

### Data Analyst

A custom tool-calling loop against Groq's OpenAI-compatible API, limited to 10 steps.

| Tool | Purpose |
| --- | --- |
| `execute_code` | Run Python with a persistent namespace and capture Matplotlib figures |
| `execute_bash` | Run a shell command with a timeout (30 s by default) |
| `list_directory`, `glob` | Browse workspace files |
| `read_file`, `write_file`, `replace_in_file` | Read and edit workspace files |
| `search_file_content` | Substring, regex or fuzzy search |

The loop retries rate-limited requests, handles malformed tool-call arguments, truncates large tool results and compresses older history locally.

When research findings exist, they are appended to the analyst's task. The accompanying instruction is currently specific to one scenario: comparing Microsoft FY2021 and FY2022 R&D expense.

### Final answer

There is no synthesis step. The response concatenates the latest output of each agent that ran.

### Graph and state

The graph registers four nodes: `planner`, `executor`, `research_agent` and `data_analyst`. The only static edge is `START` to `planner`. All other transitions are made by returning `Command(goto=...)`. The compiled graph has no checkpointer, and runs use a recursion limit of 50.

`State` extends LangGraph's `MessagesState`, which appends to the `messages` history:

| Field | Role |
| --- | --- |
| `user_query` | Original request |
| `enabled_agents` | Agents offered to the planner for the selected mode |
| `plan` | Numbered steps, each with `agent` and `action` |
| `current_step` | Position in the plan |
| `agent_query` | Task passed to the next agent |
| `final_answer` | Combined specialist output |
| `replan_flag`, `replan_attempts`, `last_reason` | Support for the currently unreachable replanning path |

An example plan:

```json
{
  "1": { "agent": "research_agent", "action": "Find the FY2021 and FY2022 R&D expense" },
  "2": { "agent": "data_analyst", "action": "Calculate the absolute and percentage change" }
}
```

### Run sequence (combined mode)

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant P as Planner
    participant E as Executor
    participant R as Research Agent
    participant D as Data Analyst
    C->>A: POST /api/runs
    A->>P: Initial state
    P->>E: Validated plan
    E->>R: Step 1 action
    R->>E: Research findings
    E->>D: Step 2 action plus findings
    D->>E: Analysis result
    E->>A: final_answer
    A->>C: Result and chart URLs
```

## RAG pipeline

AURA has two independent retrieval pipelines.

```mermaid
flowchart LR
    subgraph Report["Annual report: reranked, in memory"]
        A1["PDF"] --> A2["pypdf"] --> A3["Character split, then<br/>token split"] --> A4["MiniLM embeddings"] --> A5[("ChromaDB")]
        A5 --> A6["Retrieve and<br/>deduplicate"] --> A7["CrossEncoder<br/>rerank"]
    end

    subgraph User["User uploads: persistent"]
        B1["PDF"] --> B2["pypdf, per page"] --> B3["Character split<br/>900 / 120 overlap"] --> B4["MiniLM embeddings"] --> B5[("ChromaDB, cosine")]
        B5 --> B6["Top-k similarity"]
    end
```

| | Annual report | User uploads |
| --- | --- | --- |
| Chunking | 1,000 characters, then 256 tokens; no overlap | 900 characters, 120 overlap |
| Embeddings | `all-MiniLM-L6-v2` | `all-MiniLM-L6-v2` |
| Storage | In memory, rebuilt per process on first use | On disk in `rag/user_documents_db/` |
| Reranking | `cross-encoder/ms-marco-MiniLM-L-6-v2` | None |
| Page metadata | No | Yes |

The token splitter uses its library default, `sentence-transformers/all-mpnet-base-v2`, so that model is also downloaded.

In the agent tool, the report pipeline retrieves 2 candidates per query. Without expanded queries, reranking can therefore only reorder those 2 passages.

## Data Analyst execution and charts

```mermaid
flowchart TD
    Q["Task from executor"] --> H["Compress history if large"]
    H --> L["Groq chat completion with tool schemas"]
    L --> C{"Tool call?"}
    C -->|No| F["Final answer"]
    C -->|Yes| V{"Valid JSON arguments?"}
    V -->|No| N["Request a corrected call"]
    V -->|Yes| X["Run local tool"]
    X --> T["Append truncated result"]
    N --> H
    T --> H
```

Loop behavior, as configured in `coding_agent.py`:

- Parallel tool calls are disabled, and the loop stops after 10 steps.
- Rate-limit errors are attempted up to 4 times, with waits of 0.5 to 10 seconds.
- Tool results longer than 4,000 characters are reduced to a preview.
- History compression is considered once the estimated context reaches about 3,000 tokens. The estimate is based on character count.

### Chart delivery

1. After a successful `execute_code` call, every open Matplotlib figure is saved to `data_analyst_agent/workspace/analysis_chart_<n>.png` at 120 DPI and then closed.
2. The API records PNG modification times before the run and compares them afterwards.
3. New or changed files are returned as `{name, url}` entries in `charts`.
4. The frontend shows each chart as a thumbnail that opens the full image in a new tab.

Only PNG files at the top level of the workspace are detected. The code does not set a Matplotlib backend; on a headless server or macOS, setting `MPLBACKEND=Agg` is a sensible precaution.

## Frontend

The interface is a single client component, `frontend/src/app/page.tsx`, using the Next.js App Router. It manages state with React hooks and calls the API with `fetch`. Custom styles are in `globals.css`, which also imports Tailwind CSS.

What works in the UI:

- **Mode selection** from agent cards, a composer dropdown or the Analytics and Research sidebar items.
- **Prompting** with Enter to send and Shift+Enter for a new line, plus example cards that submit immediately.
- **Results** rendered as GitHub-flavored Markdown, including tables and links, with chart thumbnails.
- **Status feedback** through running and error states.
- **File management** to upload several files in sequence, view type, size, pages and chunks, and delete files.
- **Layout** with a collapsible sidebar and responsive breakpoints.
- **New Chat** to clear the on-screen conversation.

The conversation view is held in browser memory and is lost on reload. Each message is sent to the backend without earlier turns.

## Document and dataset uploads

| Stage | PDF | CSV / XLSX |
| --- | --- | --- |
| Validation | Extension, non-empty, 25 MB limit | Same, plus the parsed table must not be empty |
| Stored original | `rag/user_uploads/<id>.pdf` | `rag/user_uploads/<id>.<ext>` |
| Processing | Text extracted per page, chunked and embedded | Converted to `workspace/data.csv` |
| Registry status | `indexed` | `ready` |
| Deletion | Removes file and vector chunks | Removes file, and `data.csv` if it is the active dataset |

File metadata is kept in `rag/user_uploads/registry.json`. If processing fails, the stored original is removed. Deleting the active dataset does not restore an earlier one. All indexed PDFs are searched together.

## Technology stack

| Technology | Purpose in AURA |
| --- | --- |
| Groq API | Model inference (default `openai/gpt-oss-120b`) |
| LangGraph | Workflow graph, state and the ReAct research agent |
| LangChain (`core`, `openai`, `tavily`, `text-splitters`) | Messages, tools, model client, search and chunking |
| OpenAI Python SDK | Tool-calling client for the Data Analyst, pointed at Groq |
| Tavily | Public web search |
| ChromaDB | Vector storage and similarity search |
| Sentence Transformers | Embeddings, token splitting and cross-encoder reranking |
| pypdf | PDF text extraction |
| pandas, NumPy, openpyxl | Dataset loading, analysis and ranking |
| Matplotlib | Chart rendering |
| FastAPI, Uvicorn, Pydantic | HTTP API, server and request validation |
| python-dotenv, python-multipart | Configuration loading and file uploads |
| Next.js 16.5.1, React 19.3.1 | Web application |
| TypeScript 5 | Static typing |
| Tailwind CSS 4.3.3 | Styling, alongside custom CSS |
| Framer Motion | Interface transitions |
| react-markdown, remark-gfm | Markdown rendering |
| lucide-react | Icons |
| ESLint | Frontend linting |

## Project structure

```text
.
├── api.py                      # FastAPI application and file management
├── main.py                     # LangGraph workflow, agents and terminal interface
├── prompts.py                  # Graph state, agent registry and prompts
├── requirements.txt
├── rag/
│   ├── lab4_cross_encoder.py   # Annual report retrieval and reranking
│   ├── helper_utils.py         # PDF loading and chunking
│   └── user_documents.py       # Uploaded PDF indexing, search and deletion
├── data_analyst_agent/
│   ├── coding_agent.py         # Tool-calling loop
│   ├── tools.py                # Local tool implementations
│   ├── tools_schemas.py        # Tool schemas
│   └── main.py                 # Legacy standalone entry point
└── frontend/
    ├── public/
    └── src/app/                # page.tsx, layout.tsx, globals.css
```

## Getting started

### Prerequisites

- Python 3.12 or later (required by the pinned NumPy version)
- Node.js 20.9 or later, with npm
- A [Groq](https://console.groq.com) API key
- A [Tavily](https://tavily.com) API key
- Network access for the APIs and first-time model downloads

### Backend

```bash
git clone <repository-url>
cd <repository-directory>

python -m venv venv
source venv/bin/activate        # Windows PowerShell: venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `.env` in the project root:

```env
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
GROQ_MODEL=openai/gpt-oss-120b
```

Start the API:

```bash
uvicorn api:app --host 127.0.0.1 --port 8000
```

Check it at `http://127.0.0.1:8000/health`. Interactive API documentation is at `http://127.0.0.1:8000/docs`.

For development you can add `--reload`. Files written by the analyst inside the project may trigger restarts.

### Annual report (optional)

The report PDF is not included in the repository. To use the report RAG tool, obtain Microsoft's 2022 Annual Report and save it as:

```text
rag/microsoft_annual_report_2022.pdf
```

Without it, a run that calls this tool is expected to fail. Uploaded document RAG does not depend on it.

### Frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`. To use a different API address, create `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

For a production build, run `npm run build` followed by `npm start`.

## Configuration

| Variable | Used by | Required | Default |
| --- | --- | --- | --- |
| `GROQ_API_KEY` | Backend | Yes | None |
| `TAVILY_API_KEY` | Backend | Yes, at startup | None |
| `GROQ_MODEL` | Backend | No | `openai/gpt-oss-120b` |
| `NEXT_PUBLIC_API_URL` | Frontend | No | `http://127.0.0.1:8000` |

The Groq base URL, CORS origins (`localhost:3000` and `127.0.0.1:3000`), upload limit and retrieval settings are defined in code.

## Usage

## Application Preview

![AURA Dashboard](screenshots/aura-dashboard.png)

### Web interface

| UI label | API mode | Intended use |
| --- | --- | --- |
| Research Agent | `research` | Web and document research |
| Data Scientist | `data_analysis` | Dataset analysis and charts |
| Report Agent | `combined` | Research followed by analysis |

"Report Agent" is a mode that enables both agents, not a third agent.

Example prompts:

- *Data analysis* (upload a sales CSV first): "Calculate total revenue and monthly trends, and create a bar chart."
- *Research*: "Summarize recent developments in agentic AI and include source links."
- *Uploaded document*: "What are the main conclusions of my uploaded report? Cite page numbers."
- *Combined* (requires the annual report): "Find Microsoft's FY2021 and FY2022 R&D expense and calculate the change."

The most recently uploaded CSV or XLSX becomes the active dataset (`data.csv`). Only the first worksheet of an XLSX file is read.

### Workflows

**Analyze a dataset**

1. Upload a CSV or XLSX file with the paperclip button.
2. Return to Home, select **Data Scientist** and describe the analysis and chart you want.
3. Review the written result and open the generated chart.

**Question your own documents**

1. Upload a text-based PDF and confirm it shows as **Indexed**.
2. Select **Research Agent** and ask about the document.
3. Check the cited filename and page against the source.

**Research, then calculate**

1. Add the annual report as described in setup.
2. Select **Report Agent** and ask for the R&D comparison.
3. The research findings are passed to the analyst for calculation.

### Terminal

```bash
python main.py
```

Optionally supply a CSV path, type a task, then enter `END` on its own line.

## API reference

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Service status |
| `POST` | `/api/runs` | Run the agent workflow |
| `GET` | `/api/files` | List uploaded files |
| `POST` | `/api/files/upload` | Upload a PDF, CSV or XLSX (multipart field `file`) |
| `DELETE` | `/api/files/{file_id}` | Delete an upload and its indexed chunks |
| `GET` | `/api/charts/{filename}` | Serve a file from the analyst workspace |

### Run a workflow

```bash
curl -X POST http://127.0.0.1:8000/api/runs \
  -H "Content-Type: application/json" \
  -d '{"query": "Summarize the dataset and chart the main trend", "mode": "data_analysis"}'
```

`query` is a non-empty string. `mode` is `research`, `data_analysis` or `combined`.

Response shape (values are illustrative):

```json
{
  "status": "completed",
  "mode": "data_analysis",
  "result": "data_analyst:\n...",
  "charts": [
    { "name": "analysis_chart_1", "url": "/api/charts/analysis_chart_1.png" }
  ]
}
```

The request is synchronous. Workflow runs are serialized with a process-level lock, and results are not streamed.

### Upload a file

```bash
curl -X POST http://127.0.0.1:8000/api/files/upload -F "file=@sales.csv"
```

The response contains `status` and a `file` object with `id`, `filename`, `type`, `status`, `size`, `chunks` and `pages`.

### Errors

| Status | Cause |
| --- | --- |
| `400` | Blank query, unsupported or empty file, or file processing failure |
| `404` | Unknown file ID |
| `413` | File larger than 25 MB |
| `422` | Request validation failure |
| `500` | Workflow failure or unreadable file registry |

## Security

**Run AURA only on a trusted machine, with trusted inputs, bound to localhost.**

- **Unsandboxed execution.** `execute_code` runs Python inside the API process and `execute_bash` runs shell commands. Both can reach files outside the workspace and environment variables, including API keys. Path checks apply only to the file tools.
- **Prompt injection.** In combined mode, text derived from web pages and PDFs is passed to the agent that can execute code.
- **No authentication or rate limiting.** CORS restricts browser origins but is not access control.
- **Exposed workspace.** `/api/charts` serves every file in the workspace, including `data.csv`.
- **External processing.** Prompts, retrieved passages and tool output, which may contain your data, are sent to Groq. Search queries are sent to Tavily.

A shared deployment would need at least an isolated execution environment, authentication, per-user storage and restricted file serving.

## Limitations

**Orchestration**

- Replanning is implemented but unreachable.
- The mode restricts which agents the planner is offered, but plan validation accepts any registered agent, so the restriction is not strictly enforced.
- Multiple steps for the same agent keep only the latest output in the final answer.
- The combined-mode analysis instruction is specific to the Microsoft R&D scenario.

**State and concurrency**

- Each run is independent. There is no conversation memory or saved history.
- Uploads, the active dataset, the Python namespace and the workspace are shared by all clients.
- The workflow lock does not cover uploads or deletions.
- Chart numbering restarts with the server, so older chart files can be overwritten.

**Retrieval**

- No OCR, so scanned PDFs without a text layer are not supported.
- No retrieval or answer-quality evaluation is included.

**Frontend**

- History and Settings views, notifications, image upload, saved prompts, sign-out and the Pro upgrade card are visual placeholders.
- The user profile and "Online" indicator are static.
- The UI has fields for KPIs and insights that the API does not return.

**Engineering**

- No automated tests, CI, container setup or deployment configuration.
- `python data_analyst_agent/main.py` fails on import. Use `python main.py` instead.

## Project status

AURA is a functional prototype under active development. It is not production-ready.

## Future improvements

These are proposals and are not implemented.

| Priority | Improvement |
| --- | --- |
| 1 | Run generated code in an isolated sandbox and serve only chart files |
| 2 | Add authentication and per-user storage |
| 3 | Enforce mode restrictions and enable or remove replanning |
| 4 | Generalize the research-to-analysis handoff and add a synthesis step |
| 5 | Add automated tests, retrieval evaluation and CI |
| 6 | Add reranking to user document search and OCR for scanned PDFs |
| 7 | Stream progress and persist conversation history |
| 8 | Provide `.env.example`, sample data and container setup |

## Conclusion

AURA connects planning, web research, document retrieval and code-based analysis in one full-stack application. It demonstrates the main building blocks of an agentic system end to end. Its open work, chiefly execution isolation, access control and evaluation, is what separates the current prototype from a deployable service.

## Acknowledgements

Source comments indicate that the Data Analyst loop is adapted from a DeepLearning.AI coding agent lesson, and its tools and schemas from that lesson's E2B-based agent. AURA runs these tools locally rather than in E2B.

## License

No license file is currently included.
