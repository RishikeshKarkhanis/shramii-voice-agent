from pydantic import BaseModel, Field


class RAGInput(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    question: str = Field(min_length=1)

    language: str = "english"


class RetrievedSource(BaseModel):

    chunk_id: str

    source: str

    section: str

    content: str

    distance: float


class GeneratedAnswer(BaseModel):

    answer: str = Field(description="Answer grounded in the supplied context")

    answer_found: bool = Field(
        description="Whether the context contains the requested information"
    )

    source_ids: list[str] = Field(
        default_factory=list, description="Chunk IDs supporting the answer"
    )

    reason: str = Field(description="Brief explanation of answer availability")


class RAGResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    question: str

    answer: str

    answer_found: bool

    human_handoff: bool

    reason: str

    sources: list[RetrievedSource] = Field(default_factory=list)

    retrieved_sources: list[RetrievedSource] = Field(default_factory=list)

    error: str | None = None
