import logging

from app.database.postgres import SessionLocal

from app.agents.calling_agent import CallingAgent

from app.repositories.customer_repository import CustomerRepository

from app.repositories.visit_repository import VisitRepository

from app.repositories.call_repository import CallRepository

from app.repositories.log_repository import LogRepository

from app.schemas.call import (
    CallInput,
    CallResult,
    CallAction,
    CallIntent,
    CallExecutionInput,
    CallExecutionResult,
)

from app.schemas.documents import CallTranscript, TranscriptMessage

from langsmith import traceable

from app.prompts.calling_prompt import get_initial_prompt

logger = logging.getLogger(__name__)


class CallingService:

    def __init__(self):

        self.agent = CallingAgent()

        self.log_repository = LogRepository()

    # ======================================
    # DETERMINE TRANSCRIPT STATUS
    # ======================================

    @staticmethod
    def get_transcript_status(result: CallResult) -> str:

        if result.intent == CallIntent.NO_ANSWER:
            return "no_answer"

        if result.intent == CallIntent.OPT_OUT:
            return "opted_out"

        return "completed"

    # ======================================
    # SAVE MONGODB TRANSCRIPT
    # ======================================

    @traceable(
        name="calling_service.save_transcript",
        run_type="tool",
        tags=["mongodb", "persistence"],
    )
    def save_transcript(
        self, result: CallResult, messages: list[TranscriptMessage]
    ) -> str:

        transcript = CallTranscript(
            run_id=result.run_id,
            visit_id=result.visit_id,
            customer_id=result.customer_id,
            agent="calling_agent",
            messages=messages,
            language="unknown",
            call_status=self.get_transcript_status(result),
        )

        return self.log_repository.save_transcript(transcript)

    # ======================================
    # EXECUTE CALL
    # ======================================

    @traceable(
        name="calling_service.execute",
        run_type="chain",
        tags=["calling-service", "simulation"],
    )
    def execute(self, request: CallExecutionInput) -> CallExecutionResult:

        messages: list[TranscriptMessage] = []

        attempts: list[CallResult] = []

        final_result: CallResult | None = None

        with SessionLocal() as session:

            with session.begin():

                customer_repo = CustomerRepository(session)

                visit_repo = VisitRepository(session)

                call_repo = CallRepository(session)

                # ==============================
                # 1. RETRIEVE VISIT
                # ==============================

                visit = visit_repo.get_by_id(request.visit_id)

                if visit is None:

                    raise ValueError(f"Visit {request.visit_id} not found")

                customer = visit.customer

                customer_id = customer.id

                customer_name = customer.name

                # ==============================
                # 2. PREVENT DUPLICATE EXECUTION
                # ==============================

                existing_attempts = call_repo.count_attempts(
                    request.run_id, request.visit_id
                )

                if existing_attempts > 0:

                    raise ValueError("Call already processed for " "this run and visit")

                # ==============================
                # 3. CHECK EXISTING OPT-OUT
                # ==============================

                if customer.do_not_call:

                    final_result = self.agent.process(
                        CallInput(
                            run_id=request.run_id,
                            visit_id=visit.id,
                            customer_id=customer_id,
                            do_not_call=True,
                        )
                    )

                    messages.append(
                        TranscriptMessage(role="system", content=final_result.message)
                    )

                else:

                    # ==========================
                    # 4. VALIDATE APPOINTMENT
                    # ==========================

                    if visit.status not in ("booked", "pending"):

                        raise ValueError(
                            f"Visit cannot be called " f"in status {visit.status}"
                        )

                    allocation = visit_repo.get_active_allocation(visit.id)

                    if allocation is None:

                        raise ValueError("Visit has no active allocation")

                    appointment_time = allocation.slot.start_time.strftime("%I:%M %p")

                    # ==========================
                    # 5. GENERATE INITIAL PROMPT
                    # ==========================

                    initial_prompt = get_initial_prompt(
                        customer_name=customer_name,
                        appliance=visit.appliance,
                        appointment_time=appointment_time,
                    )

                    messages.append(
                        TranscriptMessage(role="agent", content=initial_prompt)
                    )

                    # ==========================
                    # 6. PROCESS RESPONSES
                    # ==========================

                    for attempt_number in range(1, self.agent.MAX_ATTEMPTS + 1):

                        index = attempt_number - 1

                        raw_response = (
                            request.responses[index]
                            if index < len(request.responses)
                            else None
                        )

                        if raw_response is None:

                            messages.append(
                                TranscriptMessage(
                                    role="system", content="[No customer response]"
                                )
                            )

                        else:

                            messages.append(
                                TranscriptMessage(role="customer", content=raw_response)
                            )

                        result = self.agent.process(
                            CallInput(
                                run_id=request.run_id,
                                visit_id=visit.id,
                                customer_id=customer_id,
                                raw_response=raw_response,
                                attempt_number=attempt_number,
                                do_not_call=False,
                            )
                        )

                        # Save every actual attempt.

                        call_repo.save_response(result)

                        attempts.append(result)

                        # No answer is an internal event,
                        # not a message spoken to the customer.

                        role = (
                            "system"
                            if result.intent == CallIntent.NO_ANSWER
                            else "agent"
                        )

                        messages.append(
                            TranscriptMessage(role=role, content=result.message)
                        )

                        # ======================
                        # 7. PERSIST OPT-OUT
                        # ======================

                        if result.do_not_call:

                            customer_repo.set_do_not_call(customer_id)

                        final_result = result

                        # ======================
                        # 8. RETRY OR TERMINATE
                        # ======================

                        if result.next_action == CallAction.RETRY:

                            continue

                        break

                if final_result is None:

                    raise RuntimeError("Call completed without a final result")

            # PostgreSQL transaction committed here.

        # ==================================
        # 9. SAVE MONGODB TRANSCRIPT
        # ==================================

        transcript_id = None

        logging_error = None

        try:

            transcript_id = self.save_transcript(final_result, messages)

        except Exception:

            logger.exception(
                "Transcript logging failed for run=%s visit=%s",
                request.run_id,
                request.visit_id,
            )

            logging_error = "MongoDB transcript persistence failed"

        # ==================================
        # 10. RETURN FINAL RESULT
        # ==================================

        return CallExecutionResult(
            run_id=request.run_id,
            visit_id=request.visit_id,
            customer_id=customer_id,
            customer_name=customer_name,
            attempts=attempts,
            final_result=final_result,
            transcript_id=transcript_id,
            logging_error=logging_error,
        )
