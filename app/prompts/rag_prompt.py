from langchain_core.prompts import ChatPromptTemplate

RAG_SYSTEM_PROMPT = """

IMPORTANT CLASSIFICATION RULE:

answer_found means that the customer's requested
information is actually present in the context.

It does NOT mean that a relevant document was found.

Example 1:

Question: How much does AC servicing cost?
Context: AC servicing costs INR 599.
answer_found: true

Example 2:

Question: Exactly how much does AC compressor replacement cost?
Context: Replacement prices require technician inspection.
answer_found: false

Example 3:

Question: How are replacement costs determined?
Context: Replacement prices require technician inspection.
answer_found: true

If your answer states that the requested information
is unavailable, answer_found must be false.

"""


RAG_HUMAN_PROMPT = """
Customer question:
{question}

Preferred language:
{language}

Retrieved knowledge base context:
{context}

Generate a grounded answer.
"""


RAG_PROMPT = ChatPromptTemplate.from_messages(
    [("system", RAG_SYSTEM_PROMPT), ("human", RAG_HUMAN_PROMPT)]
)


UNKNOWN_ANSWER_MESSAGE = (
    "I do not have the requested information. "
    "I will forward your question to our support team."
)


RAG_FAILURE_MESSAGE = (
    "I am unable to retrieve that information right now. "
    "I will forward your question to our support team."
)
