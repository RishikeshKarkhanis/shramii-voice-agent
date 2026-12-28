# Shramii Voice AI Agent

An AI-powered appliance repair appointment management system that
automates customer conversations, appointment scheduling, waiting-list
allocation and human escalation using LangChain and LangGraph.

Developed as part of the Shramii AI/ML Internship Assignment.

## Demo Video

https://drive.google.com/file/d/1saQnWyhkpspy1spgORftNHVlf2uwYp-Z/view?usp=sharing

## Features

- Automated appointment confirmation, cancellation and rescheduling.
- Simulated DTMF-based customer calling.
- English, Hindi and Hinglish conversation support.
- Structured customer information extraction using Google Gemini.
- Retrieval-Augmented Generation (RAG) for service-related FAQs.
- Conditional multi-agent orchestration using LangGraph.
- Conflict-aware technician scheduling.
- Automatic waiting-list allocation.
- High-priority escalation for urgent safety concerns.
- Persistent customer opt-out preferences.
- PostgreSQL and MongoDB integration.
- LangSmith tracing and failure monitoring.
- REST API with interactive Swagger documentation.
- Interactive Streamlit operations dashboard.
- Individual and batch customer simulations.
- Technician-wise timetable, schedule integrity checks and CSV export.
- Conversation audit logs, priority-based handoff monitoring and JSON export.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11 |
| Backend | FastAPI |
| Frontend | Streamlit |
| Data Processing and Visualization | Pandas, Streamlit |
| HTTP Client | HTTPX |
| LLM | Google Gemini |
| LLM Framework | LangChain |
| Agent Orchestration | LangGraph |
| Vector Database | FAISS |
| Embeddings | Google Gemini Embeddings |
| Relational Database | PostgreSQL (Supabase) |
| Document Database | MongoDB Atlas |
| ORM | SQLAlchemy |
| Data Validation | Pydantic |
| Observability | LangSmith |
| Testing | Pytest |
| API Documentation | Swagger UI |

## System Architecture

```mermaid
flowchart TD
    UI[Streamlit Dashboard] --> A[FastAPI]
    CLI[Simulation CLI] --> B[Batch Workflow]
    A --> B
    A --> C[LangGraph Customer Workflow]
    A --> Q[Schedule and Audit Services]
    Q --> N
    Q --> O
    B --> C

    C --> D[Calling Agent]
    D --> E[Detail Agent]
    D --> F[Decision Preparation]

    E --> G[Gemini LLM]
    E --> H[RAG Pipeline]
    H --> I[FAISS Knowledge Base]
    H --> E

    E --> J[Human Handoff]
    E --> F
    J --> F

    F --> R[Prepared Decision]
    R -->|Batch execution only| K[Batch Decision Agent]
    K --> L[Technician Scheduling]
    K --> M[Waiting List Allocation]

    L --> N[(PostgreSQL)]
    M --> N
    K --> O[(MongoDB)]

    D --> P[LangSmith]
    E --> P
    H --> P
    K --> P
```

For detailed diagrams, including the conditional LangGraph workflow, scheduling
algorithm, PostgreSQL ER diagram and MongoDB audit architecture, see
[Architecture and Workflow Diagrams](docs/diagrams/README.md).

## Agent Responsibilities

### Calling Agent

- Simulates outbound customer calls.
- Interprets DTMF responses.
- Handles invalid inputs and unanswered calls.
- Records customer responses.
- Detects opt-out requests.

Supported responses:

| Input | Action |
|---|---|
| 1 | Confirm appointment |
| 2 | Cancel appointment |
| 3 | Reschedule appointment |
| Invalid input | Retry |
| No answer | Retain pending appointment |
| Opt-out request | Disable future calls |

### Detail Agent

Uses LangChain and structured LLM output to extract:

- Appliance type.
- Appliance problem.
- Address landmark.
- Preferred appointment time.
- Customer intent.
- Conversation language.
- Urgent safety concerns.
- FAQ questions.
- Ambiguous information.

The agent requests clarification when necessary and
escalates unresolved conversations to human operators.

### RAG Pipeline

Retrieves relevant information from a local knowledge base
containing service FAQs, pricing information and policies.

The pipeline uses Gemini embeddings and FAISS similarity search.

When reliable information is unavailable, the system avoids
inventing an answer and initiates human handoff.

### Decision Agent

Uses deterministic scheduling logic to:

- Confirm existing appointments.
- Release cancelled appointment slots.
- Reschedule appointments.
- Offer alternatives when requested slots are occupied.
- Allocate released slots to eligible waiting-list customers.
- Prevent duplicate technician and visit allocations.
- Preserve bookings when customer intent is unresolved.

The LLM does not directly modify appointment schedules.

## Database Architecture

### PostgreSQL

PostgreSQL acts as the authoritative source for structured,
transactional business data.

Tables:

- customers
- technicians
- visits
- technician_slots
- waiting_list
- call_responses
- final_schedule

PostgreSQL was selected for relational integrity,
transaction management and database-level constraints.

Partial unique indexes prevent multiple active allocations
for the same technician slot or customer visit.

### MongoDB

MongoDB stores flexible conversation and audit records.

Stored document types:

- Calling and detail conversation transcripts.
- Structured extraction results.
- Decision logs (`decision_logs`).
- Human handoff records.
- Waiting-list interaction logs.

MongoDB was selected because conversation transcripts,
structured extraction results and decision metadata can
vary in structure.

Both databases use simulation run IDs and visit IDs
to correlate execution records.

## Project Structure

```text
shramii-voice-agent/
├── app/
│   ├── agents/
│   ├── api/
│   │   └── endpoints/
│   ├── database/
│   ├── graph/
│   │   └── nodes/
│   ├── prompts/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   ├── config.py
│   └── main.py
├── data/
│   ├── knowledge_base/
│   ├── training/
│   ├── seed_data.json
│   └── scenarios.json
├── frontend/
│   ├── components/
│   │   └── common.py
│   ├── views/
│   │   ├── overview.py
│   │   ├── simulation.py
│   │   ├── schedule.py
│   │   └── audit.py
│   ├── api_client.py
│   ├── config.py
│   └── app.py
├── .streamlit/
│   └── config.toml
├── docs/
│   ├── diagrams/
│   │   └── README.md
│   ├── langsmith/
│   ├── schema.sql
│   ├── INTEGRATION_DESIGN.md
│   └── TEST_REPORT.md
├── scripts/
├── tests/
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
├── requirements-lock.txt
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL

cd shramii-voice-agent
```

Replace `YOUR_REPOSITORY_URL` with the actual GitHub repository URL.
For a private repository, ensure the reviewer has access.

### 2. Create a virtual environment

```bash
python3.11 -m venv .venv

source .venv/bin/activate
```

For Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

For the pinned development environment:

```bash
pip install -r requirements-lock.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Configure the following variables:

```env
DATABASE_URL=your_postgresql_connection_string

MONGODB_URI=your_mongodb_connection_string
MONGODB_DATABASE=shramii

GOOGLE_API_KEY=your_google_api_key
LLM_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=models/gemini-embedding-001

LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=shramii-voice-agent

API_BASE_URL=http://127.0.0.1:8000/api
```

Configure LANGSMITH_ENDPOINT if required by your
LangSmith workspace region.

Never commit the populated .env file.

### 5. Initialize PostgreSQL

Create a PostgreSQL database and execute:

```text
docs/schema.sql
```

For Supabase, execute the schema using the SQL Editor.

### 6. Seed the mock database

```bash
python -m scripts.seed_database
```

The initial dataset contains:

- 10 booked customer appointments.
- 3 technicians.
- 4 waiting-list customers.
- Technician working slots and availability.

Appointments are generated for tomorrow using
the Asia/Kolkata timezone.

## Running the Application

### Option 1: Command-line simulation

```bash
python -m scripts.run_simulation
```

Simulation reports are generated inside:

```text
data/reports/
```

### Option 2: REST API

```bash
uvicorn app.main:app --reload
```

Open Swagger UI:

http://127.0.0.1:8000/docs

Alternative API documentation:

http://127.0.0.1:8000/redoc

The application is intended for local demonstration
with a single server worker.

### Option 3: Streamlit Dashboard

Start the backend in one terminal:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Activate the virtual environment in a second terminal and run:

```bash
streamlit run frontend/app.py
```

Open http://127.0.0.1:8501.

The dashboard provides five operational views:

| View | Purpose |
|---|---|
| Overview | Appointment statistics, technician workloads and service health |
| Customer Simulation | Individual customer workflow preview |
| Batch Simulation | Default scenario execution with eligibility checks |
| Technician Schedule | Timetable, integrity checks and CSV export |
| Audit & Handoffs | Historical run logs, transcripts, decisions and escalation queue |

The frontend communicates with FastAPI through REST APIs. Agent logic,
database operations and scheduling remain in the backend.

**Important:** Run the default batch through the CLI, API or dashboard,
not all three on the same dataset. Batch execution changes appointment
records. Individual simulations may also persist call responses and opt-outs.
Use fresh mock data for each independent demonstration. The readiness check
is advisory; the backend remains authoritative. No automatic reset is performed.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/health | Application health |
| GET | /api/health/services | External service connectivity |
| GET | /api/visits/tomorrow | Tomorrow's appointments |
| POST | /api/simulation/run | Execute batch simulation |
| POST | /api/simulation/visit/{visit_id} | Execute individual customer workflow |
| GET | /api/schedule/tomorrow | Technician-wise final schedule |
| GET | /api/handoffs | Pending human handoffs |
| GET | /api/logs/{run_id} | Simulation audit records |

### Execute a batch simulation

```bash
curl -X POST \
  http://127.0.0.1:8000/api/simulation/run \
  -H "Content-Type: application/json" \
  -d '{"scenario_name":"default"}'
```

### Retrieve the final schedule

```bash
curl http://127.0.0.1:8000/api/schedule/tomorrow
```

### Execute an individual customer workflow

```bash
curl -X POST \
  http://127.0.0.1:8000/api/simulation/visit/1 \
  -H "Content-Type: application/json" \
  -d '{
    "call_responses": ["7", "1"],
    "detail_responses": [
      "My AC is not cooling.",
      "Near C21 Mall.",
      "9 AM works for me."
    ],
    "alternative_responses": []
  }'
```

The individual endpoint executes conversation and decision
preparation. It does not apply final batch scheduling.

It may persist conversation records and customer opt-out
preferences, so it is not a read-only endpoint.

Run individual demonstrations and batch simulations
against appropriately prepared mock data.

## Example Structured Extraction

Customer response:

> Mera AC cooling nahi kar raha hai.
> Main C21 Mall ke paas rehta hoon.
> Subah 9 baje theek hai.

Example structured output:

```json
{
    "appliance": "AC",
    "problem": "Not cooling",
    "landmark": "C21 Mall",
    "preferred_time": "09:00:00",
    "intent": "confirm",
    "language": "hinglish",
    "urgent": false,
    "urgency_reason": null,
    "faq_question": null,
    "ambiguous_time": false
}
```

## Simulation Results

The successful live API integration run
SIM-6F93B8B15318 produced the following outcomes:

| Metric | Result |
|---|---:|
| Original customer workflows | 10 |
| Completed workflows | 10 |
| Failed workflows | 0 |
| Confirmed appointments | 2 |
| Cancelled appointments | 2 |
| Rescheduled appointments | 1 |
| Pending appointments | 1 |
| Customer opt-outs | 1 |
| Human handoffs | 3 |
| Waiting-list allocations | 3 |
| Final scheduled appointments | 11 |
| Double bookings | 0 |

## Testing

The project includes automated tests covering:

- Calling Agent response interpretation.
- Structured detail extraction.
- RAG retrieval and validation.
- Appointment scheduling.
- Waiting-list allocation.
- LangGraph conditional routing.
- Human handoff.
- API validation and error handling.
- Database integrity.
- Training dataset validation.

Run the regression suite:

```bash
pytest -q --disable-warnings
```

Run live API integration tests against a fresh mock dataset
with the FastAPI server running:

```bash
python -m scripts.test_api_integration
```

The recorded successful integration run passed all
42 live API checks. These are historical results, not a claim that
subsequent frontend changes have been fully regression-tested.

### Mandatory Assignment Scenarios

| Scenario | Expected Behaviour |
|---|---|
| Invalid DTMF response | Retry customer input |
| No answer | Retain pending appointment |
| Changed customer intent | Respect updated intent |
| Ambiguous preferred time | Clarify or escalate |
| Occupied slot | Offer available alternatives |
| Burning smell | High-priority safety handoff |
| Unknown repair cost | Avoid hallucination and escalate |
| Customer opt-out | Disable future calls |

Detailed test evidence:

- [Final Test Report](docs/TEST_REPORT.md)
- [API Integration Results](docs/api_integration_results.txt)
- [Assignment Test Results](docs/assignment_test_results.json)
- [Critical Case Results](docs/critical_case_results.txt)
- [Database Verification](docs/integration_test_results.txt)

## SQL Query: Tomorrow's Technician Schedule

```sql
SELECT *
FROM public.schedule_details
WHERE slot_date =
    (NOW() AT TIME ZONE 'Asia/Kolkata')::DATE + 1
AND allocation_status = 'active'
ORDER BY technician_name, start_time;
```

## MongoDB Query: Human Handoff Decisions

```javascript
db.decision_logs.find({
    human_handoff: true
})
```

Pending escalations can also be retrieved through `GET /api/handoffs`.

## LangSmith Observability

LangSmith monitors:

- LLM invocations.
- Agent execution.
- LangGraph workflows.
- Structured outputs.
- Execution latency.
- Runtime errors.

An earlier integration run encountered Gemini rate-limit
errors. The system handled affected conversations through
human handoff.

A shared application-level rate limiter was introduced,
and a subsequent integration run passed all 42 checks.

[LangSmith Documentation](docs/langsmith/README.md)

## Training Dataset

The repository includes 10 synthetic customer response
examples in JSONL format.

- 4 English examples.
- 3 Hindi examples.
- 3 Hinglish examples.

Each example maps natural-language input to structured
JSON output.

No actual model fine-tuning has been performed.

[Training Dataset](data/training/customer_responses.jsonl)

## Resetting the Mock Database

For a fresh demonstration:

```bash
python -m scripts.seed_database --reset
```

WARNING: This command clears existing mock PostgreSQL
business records and recreates the initial dataset.

Historical MongoDB audit records are retained.

Do not reset a database containing important records
or evidence required for an existing simulation.

## Integration Design

The proposed real-world integration covers outbound telephony, DTMF and
speech processing, webhook APIs, database integration, security,
idempotency and failure recovery. These are proposed extensions rather
than implemented live calling features.

[Real-world Integration Design](docs/INTEGRATION_DESIGN.md)

## Documentation

- [Architecture and Workflow Diagrams](docs/diagrams/README.md)
- [Real-world Integration Design](docs/INTEGRATION_DESIGN.md)
- [PostgreSQL Schema](docs/schema.sql)
- [Final Test Report](docs/TEST_REPORT.md)
- [LangSmith Documentation](docs/langsmith/README.md)
- [Training Dataset](data/training/customer_responses.jsonl)

The architecture documentation contains five Mermaid diagrams rendered
directly by GitHub; no separate image files are required.

## Limitations

- Customer calls are simulated using text responses.
- Real telephony, speech recognition and speech synthesis
  are outside the current implementation.
- The knowledge base contains mock service information.
- External LLM availability and rate limits may affect
  execution.
- The API is intended for local demonstration and does
  not implement production authentication.
- Simulation locking and LLM rate limiting are process-local.
- The dashboard is intended for local use with mock customer data; exports
  may include customer addresses and landmarks.
- Dashboard integrity checks inspect the returned active schedule and do
  not replace database constraints.
- PostgreSQL and MongoDB writes are not covered by a
  distributed transaction.
- The small training dataset is intended for demonstration,
  not production model training.

## Future Enhancements

- Real telephony integration with customer consent.
- Speech-to-text and text-to-speech support.
- Technician authentication and dedicated operator accounts.
- Human handoff resolution and case management.
- Real-time dashboard updates.
- Authentication and role-based access control.
- Background job processing.
- Distributed rate limiting.
- Idempotent webhook processing.
- Production deployment and monitoring.

## Author

**Rishikesh Karkhanis**

B.Tech Computer Science and Engineering (AI & ML)

Acropolis Institute of Technology and Research, Indore.

Developed for the Shramii AI/ML Internship Assignment.