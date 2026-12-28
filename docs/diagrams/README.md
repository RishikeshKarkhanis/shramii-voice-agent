# Shramii Voice AI Agent — Architecture Documentation

This document describes the system architecture, conditional
agent orchestration, appointment scheduling logic, relational
database design and audit logging architecture.

## 1. System Architecture

The system follows a modular architecture with a Streamlit
frontend, FastAPI backend, LangGraph orchestration and
dedicated operational and audit databases.

```mermaid
flowchart TD
    UI[Streamlit Dashboard] --> API[FastAPI REST API]
    CLI[Simulation CLI] --> BW[Batch Workflow]
    API --> BW
    API --> CW[LangGraph Customer Workflow]
    BW --> CW

    CW --> CA[Calling Agent]
    CW --> DA[Detail Agent]
    CW --> DP[Decision Preparation]
    CW --> HH[Human Handoff]

    DA --> LC[LangChain]
    LC --> LLM[Google Gemini]

    DA <--> RAG[RAG Service]
    RAG --> FAISS[FAISS Vector Index]
    RAG --> EMB[Gemini Embeddings]
    KB[FAQ Knowledge Base] --> FAISS

    DP --> BW
    BW --> DS[Decision Service]
    DS --> TS[Technician Scheduling]
    DS --> WL[Waiting List Allocation]

    CA --> PG[(PostgreSQL)]
    TS --> PG
    WL --> PG

    CA --> MG[(MongoDB)]
    DA --> MG
    DS --> MG

    CW -. Tracing .-> LS[LangSmith]
    DS -. Tracing .-> LS

    API --> PG
    API --> MG

    classDef frontend fill:#2563eb,color:#fff,stroke:#1d4ed8
    classDef agent fill:#7c3aed,color:#fff,stroke:#6d28d9
    classDef database fill:#059669,color:#fff,stroke:#047857
    classDef external fill:#d97706,color:#fff,stroke:#b45309

    class UI,CLI,API frontend
    class CW,CA,DA,DP,HH,DS agent
    class PG,MG,FAISS database
    class LLM,EMB,LS external
```

### Architectural Responsibilities

| Component | Responsibility |
|---|---|
| Streamlit | User interface and operational monitoring |
| FastAPI | REST API and request validation |
| LangGraph | Conditional customer workflow orchestration |
| LangChain | Prompting and structured LLM interaction |
| Gemini | Natural-language understanding |
| FAISS | Knowledge base similarity search |
| PostgreSQL | Transactional business records |
| MongoDB | Conversation and decision audit records |
| LangSmith | Execution tracing and failure monitoring |

The LLM interprets customer responses but does not directly
modify appointment allocations. Scheduling decisions are
controlled by deterministic backend services.

---

## 2. LangGraph Customer Workflow

Each customer conversation is executed through a conditional
LangGraph workflow.

The workflow handles confirmation, cancellation,
rescheduling, clarification, FAQ retrieval and human
escalation.

```mermaid
flowchart TD
    START([START]) --> CALL[Calling Agent]

    CALL --> C{Customer response}

    C -->|Confirm or reschedule| DETAIL[Detail Agent]
    C -->|Cancel, no answer or opt-out| DECISION[Decision Preparation]
    C -->|Unresolved or failure| HANDOFF[Human Handoff]

    DETAIL --> D{Conversation state}

    D -->|FAQ detected| RAG[RAG Node]
    D -->|Clarification required| DETAIL
    D -->|Urgent or unresolved| HANDOFF
    D -->|Valid details or changed intent| DECISION

    RAG --> R{Retrieval outcome}

    R -->|Answer available| DETAIL
    R -->|Unknown or failure| HANDOFF

    HANDOFF --> DECISION

    DECISION --> RESULT[Structured Decision Input]

    RESULT --> END([END])

    classDef terminal fill:#334155,color:#fff
    classDef agent fill:#2563eb,color:#fff
    classDef condition fill:#d97706,color:#fff
    classDef escalation fill:#dc2626,color:#fff
    classDef success fill:#059669,color:#fff

    class START,END terminal
    class CALL,DETAIL,RAG agent
    class C,D,R condition
    class HANDOFF escalation
    class DECISION,RESULT success
```

### Workflow Characteristics

- Conditional routing based on customer intent.
- Bounded retries for invalid DTMF responses.
- Bounded clarification for ambiguous information.
- Structured extraction using LangChain and Pydantic.
- Retrieval-grounded FAQ responses.
- High-priority escalation for urgent safety concerns.
- Persistent customer opt-out preferences.
- Safe fallback for unresolved conversations.

The customer graph prepares structured decision inputs.
Actual appointment allocation occurs in the batch decision
service.

---

## 3. Appointment Scheduling Workflow

The scheduling workflow processes original appointments
before allocating released slots to waiting-list customers.

```mermaid
flowchart TD
    START([Batch Execution]) --> LOAD[Load Tomorrow's Appointments]

    LOAD --> VALIDATE{Scenario IDs Valid?}

    VALIDATE -->|No| ERROR[Reject Simulation]
    VALIDATE -->|Yes| PROCESS[Execute Customer Workflows]

    PROCESS --> COMPLETE{All Workflows Completed?}

    COMPLETE -->|No| ABORT[Abort Batch Scheduling]
    COMPLETE -->|Yes| DECISIONS[Process Original Appointment Decisions]

    DECISIONS --> INTENT{Customer Intent}

    INTENT -->|Confirm| CONFIRM[Retain and Confirm Slot]
    INTENT -->|Cancel| CANCEL[Release Existing Slot]
    INTENT -->|Reschedule| CHECK{Requested Slot Available?}
    INTENT -->|Pending or Opt-out| RETAIN[Retain Original Slot]
    INTENT -->|Escalation| HANDOFF[Retain Booking and Flag Handoff]

    CHECK -->|Yes| RESCHEDULE[Release Old and Allocate New Slot]
    CHECK -->|No| OFFER[Offer Alternative Slots]

    OFFER --> ACCEPT{Alternative Accepted and Available?}

    ACCEPT -->|Yes| RESCHEDULE
    ACCEPT -->|No| RETAIN

    CONFIRM --> MERGE[Finish Original Decisions]
    CANCEL --> MERGE
    RESCHEDULE --> MERGE
    RETAIN --> MERGE
    HANDOFF --> MERGE

    MERGE --> FREE[Identify Genuinely Released Free Slots]

    FREE --> ELIGIBLE{Eligible Waiting-list Offer Exists?}

    ELIGIBLE -->|Yes| WAIT[Offer Slot to Eligible Customer]
    ELIGIBLE -->|No| INTEGRITY[Validate Schedule Integrity]

    WAIT --> RESPONSE{Customer Accepts?}

    RESPONSE -->|Yes| ALLOCATE[Create Visit and Allocate Slot]
    RESPONSE -->|No| CONTINUE[Continue Waiting-list Processing]

    ALLOCATE --> CONTINUE

    CONTINUE --> ELIGIBLE

    INTEGRITY --> TX{Transaction Valid?}

    TX -->|No| ROLLBACK[Rollback Changes]
    TX -->|Yes| COMMIT[Commit PostgreSQL Transaction]

    COMMIT --> AUDIT[Persist Decision Audit Records]
    AUDIT --> REPORT[Generate Final Schedule and Report]

    REPORT --> END([END])

    classDef terminal fill:#334155,color:#fff
    classDef condition fill:#d97706,color:#fff
    classDef failure fill:#dc2626,color:#fff
    classDef success fill:#059669,color:#fff

    class START,END terminal
    class VALIDATE,COMPLETE,INTENT,CHECK,ACCEPT,ELIGIBLE,RESPONSE,TX condition
    class ERROR,ABORT,ROLLBACK failure
    class COMMIT,REPORT,ALLOCATE success
```

### Scheduling Rules

1. Process original appointment decisions first.
2. Release slots only after valid cancellation or rescheduling.
3. Retain original bookings when customer intent is unresolved.
4. Validate technician specialization and working availability.
5. Offer alternatives when requested slots are unavailable.
6. Allocate only genuinely released and still-free slots.
7. Require waiting-list customer acceptance before allocation.
8. Prevent duplicate active visit and technician slot allocations.
9. Validate scheduling integrity before committing changes.

PostgreSQL transactions and database constraints provide
the authoritative protection against conflicting allocations.

Conversation records may already exist even when final
batch scheduling is aborted.

---

## 4. PostgreSQL Entity Relationship Diagram

PostgreSQL stores structured operational data, including
customers, technicians, visits, working slots, call responses,
waiting-list entries and final appointment allocations.

```mermaid
erDiagram
    CUSTOMERS ||--o{ VISITS : books
    CUSTOMERS ||--o{ WAITING_LIST : joins
    TECHNICIANS ||--o{ TECHNICIAN_SLOTS : provides
    VISITS ||--o{ CALL_RESPONSES : receives
    VISITS ||--o{ FINAL_SCHEDULE : allocated
    TECHNICIAN_SLOTS ||--o{ FINAL_SCHEDULE : assigned
    VISITS o|--o| WAITING_LIST : fulfills

    CUSTOMERS {
        int id PK
        string name
        string phone UK
        string address
        string landmark
        boolean do_not_call
        datetime created_at
    }

    TECHNICIANS {
        int id PK
        string name
        string phone UK
        string specialization
        boolean is_active
    }

    VISITS {
        int id PK
        int customer_id FK
        string appliance
        string problem
        date visit_date
        time preferred_time
        string status
        datetime created_at
        datetime updated_at
    }

    TECHNICIAN_SLOTS {
        int id PK
        int technician_id FK
        date slot_date
        time start_time
        time end_time
        boolean is_available
    }

    WAITING_LIST {
        int id PK
        int customer_id FK
        int allocated_visit_id FK
        string appliance
        string problem
        date preferred_date
        time preferred_time
        string status
        datetime created_at
    }

    CALL_RESPONSES {
        int id PK
        int visit_id FK
        string run_id
        int attempt_number
        string raw_response
        string intent
        string call_status
        datetime created_at
    }

    FINAL_SCHEDULE {
        int id PK
        int visit_id FK
        int slot_id FK
        string status
        string reason
        string run_id
        datetime created_at
        datetime updated_at
    }
```

### Database Responsibilities

| Table | Purpose |
|---|---|
| customers | Customer information and contact preferences |
| technicians | Technician information and specialization |
| visits | Appliance repair appointment records |
| technician_slots | Technician working slots and availability |
| waiting_list | Customers awaiting appointment allocation |
| call_responses | Customer call attempts and responses |
| final_schedule | Active and historical appointment allocations |

### Double-Booking Prevention

Partial unique indexes prevent multiple active allocations
for the same technician slot or customer visit.

```sql
CREATE UNIQUE INDEX uq_active_slot
ON final_schedule (slot_id)
WHERE status = 'active';

CREATE UNIQUE INDEX uq_active_visit
ON final_schedule (visit_id)
WHERE status = 'active';
```

Released allocations can remain available as historical
records without conflicting with active allocations.

The complete database definition is available in
[PostgreSQL Schema](../schema.sql).

---

## 5. MongoDB Audit Architecture

MongoDB stores flexible conversation documents, structured
extraction results, scheduling decisions and human
escalation records.

```mermaid
flowchart TD
    RUN[Simulation Run ID]

    RUN --> T[Conversation Transcripts]
    RUN --> E[Extracted Details]
    RUN --> D[Decision Logs]
    RUN --> W[Waiting List Logs]
    RUN --> H[Human Handoffs]

    T --> M[(MongoDB)]
    E --> M
    D --> M
    W --> M
    H --> M

    M --> API[Audit REST API]
    API --> UI[Streamlit Audit Dashboard]

    classDef database fill:#059669,color:#fff
    classDef document fill:#2563eb,color:#fff
    classDef frontend fill:#7c3aed,color:#fff

    class M database
    class T,E,D,W,H document
    class API,UI frontend
```

### Audit Records

| Record Type | Stored Information |
|---|---|
| Conversation Transcripts | Customer and agent messages |
| Extracted Details | Structured LLM output |
| Decision Logs | Scheduling actions and decision reasons |
| Waiting List Logs | Appointment offers and customer responses |
| Human Handoffs | Escalation categories, reasons and priorities |

Audit records are correlated using simulation run IDs,
visit IDs, customer IDs and waiting-list identifiers
where applicable.

PostgreSQL remains the authoritative source for appointment
allocations, while MongoDB provides execution history
and decision traceability.

### Human Handoff Query

```javascript
db.decision_logs.find({
    human_handoff: true
})
```

### Pending Escalation Query

```javascript
db.human_handoffs.find({
    status: "pending"
})
```

---

## 6. Design Principles

- Separation of frontend and backend responsibilities.
- Modular agent architecture.
- Conditional orchestration using LangGraph.
- Structured LLM outputs using LangChain and Pydantic.
- Retrieval-grounded FAQ responses.
- Deterministic appointment scheduling.
- Transactional database integrity.
- Database-level double-booking prevention.
- Bounded retries and clarification.
- Safe human escalation.
- Persistent customer opt-out preferences.
- Traceable agent decisions.
- Separation of operational and audit data.

## 7. Implementation Scope

These diagrams describe the logical architecture of the
implemented text-based simulation.

Live telephony, speech recognition, speech synthesis,
production authentication and asynchronous webhook
processing are proposed extensions.

PostgreSQL and MongoDB operations are not covered by
a distributed transaction. Audit persistence failures
require separate handling and reconciliation.

The diagrams are conceptual representations of the
implementation rather than automatically generated
source-code dependency graphs.

## Related Documentation

- [Project README](../../README.md)
- [Real-world Integration Design](../INTEGRATION_DESIGN.md)
- [PostgreSQL Schema](../schema.sql)
- [Final Test Report](../TEST_REPORT.md)
- [LangSmith Documentation](../langsmith/README.md)

---

Developed by **Rishikesh Karkhanis** for the Shramii
AI/ML Internship Assignment.
