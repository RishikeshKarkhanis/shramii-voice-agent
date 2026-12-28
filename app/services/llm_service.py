from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from app.config import get_settings

from langchain_core.rate_limiters import InMemoryRateLimiter

settings = get_settings()


rate_limiter = InMemoryRateLimiter(
    requests_per_second=0.15, check_every_n_seconds=0.1, max_bucket_size=1
)


@lru_cache(maxsize=1)
def get_llm():
    return ChatGoogleGenerativeAI(
        model=settings.llm_model,
        google_api_key=settings.google_api_key.get_secret_value(),
        max_retries=2,
        timeout=30,
        rate_limiter=rate_limiter,
    )


@lru_cache(maxsize=1)
def get_embeddings():
    return GoogleGenerativeAIEmbeddings(
        model=settings.embedding_model,
        google_api_key=settings.google_api_key.get_secret_value(),
    )
