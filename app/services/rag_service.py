import logging

from functools import lru_cache

from langsmith import traceable

from app.services.llm_service import get_llm

from app.services.vector_store import get_vector_store_service

from app.schemas.rag import RAGInput, RAGResult, RetrievedSource, GeneratedAnswer

from app.services.rag_validator import RAGValidator

from app.prompts.rag_prompt import (
    RAG_PROMPT,
    UNKNOWN_ANSWER_MESSAGE,
    RAG_FAILURE_MESSAGE,
)

logger = logging.getLogger(__name__)


class RAGService:

    TOP_K = 4

    def __init__(self, llm=None, vector_store_service=None):

        self.llm = llm if llm is not None else get_llm()

        self.vector_store_service = (
            vector_store_service
            if vector_store_service is not None
            else get_vector_store_service()
        )

        self.structured_llm = self.llm.with_structured_output(GeneratedAnswer)

        self.chain = RAG_PROMPT | self.structured_llm

    # ======================================
    # RETRIEVE RELEVANT DOCUMENTS
    # ======================================

    @traceable(
        name="rag_service.retrieve",
        run_type="retriever",
        tags=["rag", "faiss", "retrieval"],
    )
    def retrieve(self, question: str) -> list[RetrievedSource]:

        store = self.vector_store_service.get_vector_store()

        results = store.similarity_search_with_score(question, k=self.TOP_K)

        sources = []

        for document, score in results:

            sources.append(
                RetrievedSource(
                    chunk_id=document.metadata["chunk_id"],
                    source=document.metadata["source"],
                    section=document.metadata.get("section", "Introduction"),
                    content=document.page_content,
                    distance=float(score),
                )
            )

        return sources

    # ======================================
    # FORMAT RETRIEVED CONTEXT
    # ======================================

    @staticmethod
    def format_context(sources: list[RetrievedSource]) -> str:

        sections = []

        for source in sources:

            sections.append(
                f"Chunk ID: {source.chunk_id}\n"
                f"Source: {source.source}\n"
                f"Section: {source.section}\n"
                f"Content:\n{source.content}"
            )

        return "\n\n---\n\n".join(sections)

    # ======================================
    # GENERATE STRUCTURED ANSWER
    # ======================================

    @traceable(
        name="rag_service.generate", run_type="chain", tags=["rag", "generation"]
    )
    def generate(
        self, request: RAGInput, sources: list[RetrievedSource]
    ) -> GeneratedAnswer:

        result = self.chain.invoke(
            {
                "question": request.question,
                "language": request.language,
                "context": self.format_context(sources),
            }
        )

        if result is None:

            raise ValueError("LLM returned empty RAG output")

        if not isinstance(result, GeneratedAnswer):

            result = GeneratedAnswer.model_validate(result)

        return result

    # ======================================
    # VALIDATE SOURCE REFERENCES
    # ======================================

    @staticmethod
    def validate_sources(
        answer: GeneratedAnswer, retrieved_sources: list[RetrievedSource]
    ) -> list[RetrievedSource]:

        source_map = {source.chunk_id: source for source in retrieved_sources}

        # Reject invented source references.
        if any(chunk_id not in source_map for chunk_id in answer.source_ids):

            return []

        valid_sources = []

        for chunk_id in dict.fromkeys(answer.source_ids):

            valid_sources.append(source_map[chunk_id])

        return valid_sources

    # ======================================
    # BUILD UNKNOWN ANSWER RESULT
    # ======================================

    def unknown_result(
        self, request: RAGInput, reason: str, sources=None, answer=None, error=None
    ) -> RAGResult:

        return RAGResult(
            run_id=request.run_id,
            visit_id=request.visit_id,
            customer_id=request.customer_id,
            question=request.question,
            answer=answer or UNKNOWN_ANSWER_MESSAGE,
            answer_found=False,
            human_handoff=True,
            reason=reason,
            retrieved_sources=sources or [],
            error=error,
        )

    # ======================================
    # COMPLETE RAG PIPELINE
    # ======================================

    @traceable(
        name="rag_service.answer", run_type="chain", tags=["rag", "customer-support"]
    )
    def answer(self, request: RAGInput) -> RAGResult:

        sources = []

        try:

            sources = self.retrieve(request.question)

            if not sources:

                return self.unknown_result(
                    request, reason="No relevant documents retrieved"
                )

            generated = self.generate(request, sources)

            if not generated.answer_found:

                return self.unknown_result(
                    request, reason=generated.reason, sources=sources
                )

            valid_sources = self.validate_sources(generated, sources)

            if not valid_sources:

                return self.unknown_result(
                    request,
                    reason="Answer has no valid supporting sources",
                    sources=sources,
                )

            if not generated.answer.strip():

                return self.unknown_result(
                    request, reason="Generated answer is empty", sources=sources
                )

            is_valid, validation_reason = RAGValidator.validate(
                generated, valid_sources
            )

            if not is_valid:

                return self.unknown_result(
                    request, reason=validation_reason, sources=sources
                )

            return RAGResult(
                run_id=request.run_id,
                visit_id=request.visit_id,
                customer_id=request.customer_id,
                question=request.question,
                answer=generated.answer,
                answer_found=True,
                human_handoff=False,
                reason=generated.reason,
                sources=valid_sources,
                retrieved_sources=sources,
            )

        except Exception as exc:

            logger.exception(
                "RAG pipeline failed for run=%s visit=%s",
                request.run_id,
                request.visit_id,
            )

            return self.unknown_result(
                request,
                reason="RAG pipeline execution failed",
                sources=sources,
                answer=RAG_FAILURE_MESSAGE,
                error=type(exc).__name__,
            )


@lru_cache(maxsize=1)
def get_rag_service():

    return RAGService()
