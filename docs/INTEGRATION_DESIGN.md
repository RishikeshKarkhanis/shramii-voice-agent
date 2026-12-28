
# Shramii Voice AI Agent — Integration Design

## 1. Integration Overview

The current system implements a text-based simulation
of an automated appliance repair appointment management
workflow using FastAPI, LangChain, LangGraph, PostgreSQL
and MongoDB.

For real-world deployment, a telephony provider such as
Twilio or Exotel could be integrated with the existing
backend without redesigning the core agent logic.

## 2. Proposed Integration Architecture

Customer Phone
    |
Telephony Provider
    |
DTMF / Speech Recognition / Webhooks
    |
FastAPI Integration Layer
    |
LangGraph Workflow
    |
    +-- Calling Agent
    +-- Detail Agent
    +-- RAG Service
    +-- Decision Agent
    +-- Human Handoff
    |
    +-- PostgreSQL (Operational Data)
    +-- MongoDB (Audit Records)
    +-- LangSmith (Observability)
    |
Streamlit Operations Dashboard

## 3. API and Webhook Integration

| Endpoint | Method | Purpose | Status |
|---|---|---|---|
| /api/visits/tomorrow | GET | Retrieve scheduled visits | Implemented |
| /api/simulation/run | POST | Execute batch simulation | Implemented |
| /api/simulation/visit/{id} | POST | Simulate individual workflow | Implemented |
| /api/schedule/tomorrow | GET | Retrieve final schedule | Implemented |
| /api/handoffs | GET | Retrieve pending escalations | Implemented |
| /api/logs/{run_id} | GET | Retrieve execution audit logs | Implemented |
| /api/calls/initiate | POST | Initiate outbound customer call | Proposed |
| /api/webhooks/call-response | POST | Receive DTMF and speech input | Proposed |
| /api/webhooks/call-status | POST | Receive call lifecycle events | Proposed |

## 4. Real-world Execution Flow

1. Retrieve tomorrow's appointments and verify customer
   consent and contact preferences before initiating calls.
2. The telephony provider initiates an outbound call and
   collects DTMF responses for confirmation, cancellation
   or rescheduling.
3. Webhook events are validated and forwarded to the
   Calling Agent.
4. Confirmed or rescheduled customers receive a follow-up
   call to collect appliance issues, landmarks and
   preferred appointment times.
5. Speech-to-text converts Hindi or English responses
   into text. The Detail Agent extracts structured data,
   while text-to-speech delivers agent responses.
6. The Decision Agent validates technician availability,
   updates appointments and allocates genuinely released
   slots to eligible waiting-list customers after acceptance.
7. Unresolved or urgent cases are forwarded to human
   operators and displayed in the operations dashboard.

## 5. Database Integration

PostgreSQL is the authoritative source for customers,
visits, technicians, call responses, waiting lists
and final appointment allocations.

Transactional updates and unique active-allocation
constraints prevent technician double bookings and
duplicate visit assignments.

MongoDB stores conversation transcripts, extracted JSON,
decision reasons, waiting-list logs and human escalations.

Run IDs and visit IDs correlate operational records,
audit documents and LangSmith execution traces.

## 6. Failure Handling

| Failure | Handling Strategy |
|---|---|
| No answer | Bounded retries; retain original appointment |
| Invalid DTMF | Repeat instructions; escalate if unresolved |
| Ambiguous response | Request clarification; escalate if unresolved |
| Occupied slot | Offer alternatives; retain original until acceptance |
| Urgent safety issue | Immediate high-priority human escalation |
| Unknown FAQ | Avoid unsupported answers; escalate to human |
| Customer opt-out | Stop further automated contact |
| LLM timeout or rate limit | Bounded retries and safe escalation |
| Duplicate webhook | Idempotency key and event deduplication |
| Database conflict | Rollback transaction and revalidate allocation |
| Audit write failure | Record failure and reconcile missing audit data |

## 7. Security and Deployment Considerations

Production integration would require authenticated APIs,
HTTPS, webhook signature verification, durable event
processing, idempotency, consent records, restricted
database access and protection of customer information.

Webhook requests should be acknowledged promptly, with
long-running agent workflows processed asynchronously.

The current implementation is a local text-based
simulation. Live telephony, speech recognition,
speech synthesis and production security controls
are proposed extensions, not implemented features.
