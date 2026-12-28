import json
import hashlib

from pathlib import Path
from functools import lru_cache

from langsmith import traceable

from langchain_community.vectorstores import FAISS

from app.config import get_settings

from app.services.llm_service import get_embeddings

from app.services.knowledge_base import KnowledgeBase

BASE_DIR = Path(__file__).resolve().parents[2]

INDEX_DIR = BASE_DIR / "data" / "faiss_index"

settings = get_settings()


class VectorStoreService:

    def __init__(self, index_dir=None):

        self.index_dir = Path(index_dir) if index_dir is not None else INDEX_DIR

        self.knowledge_base = KnowledgeBase()

        self.embeddings = get_embeddings()

        self.vector_store = None

    # ======================================
    # KNOWLEDGE BASE FINGERPRINT
    # ======================================

    def get_fingerprint(self) -> str:

        chunks = self.knowledge_base.build()

        payload = {
            "embedding_model": settings.embedding_model,
            "chunks": [
                {"content": chunk.page_content, "metadata": chunk.metadata}
                for chunk in chunks
            ],
        }

        content = json.dumps(payload, sort_keys=True, ensure_ascii=False)

        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    # ======================================
    # CHECK EXISTING INDEX
    # ======================================

    def index_exists(self) -> bool:

        required_files = ["index.faiss", "index.pkl", "manifest.json"]

        return all((self.index_dir / filename).is_file() for filename in required_files)

    def index_is_current(self) -> bool:

        if not self.index_exists():
            return False

        try:

            manifest = json.loads(
                (self.index_dir / "manifest.json").read_text(encoding="utf-8")
            )

            return manifest.get("fingerprint") == self.get_fingerprint()

        except (OSError, ValueError):

            return False

    # ======================================
    # BUILD VECTOR STORE
    # ======================================

    @traceable(
        name="vector_store.build", run_type="chain", tags=["rag", "faiss", "embeddings"]
    )
    def build_index(self) -> FAISS:

        chunks = self.knowledge_base.build()

        self.vector_store = FAISS.from_documents(
            documents=chunks, embedding=self.embeddings
        )

        self.save_index()

        return self.vector_store

    # ======================================
    # SAVE INDEX
    # ======================================

    def save_index(self):

        if self.vector_store is None:

            raise ValueError("Vector store has not been initialized")

        self.index_dir.mkdir(parents=True, exist_ok=True)

        self.vector_store.save_local(str(self.index_dir))

        manifest = {
            "embedding_model": settings.embedding_model,
            "fingerprint": self.get_fingerprint(),
            "document_count": (self.vector_store.index.ntotal),
            "embedding_dimensions": (self.vector_store.index.d),
        }

        (self.index_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )

    # ======================================
    # LOAD EXISTING INDEX
    # ======================================

    @traceable(name="vector_store.load", run_type="chain", tags=["rag", "faiss"])
    def load_index(self) -> FAISS:

        if not self.index_exists():

            raise FileNotFoundError("FAISS index does not exist")

        self.vector_store = FAISS.load_local(
            folder_path=str(self.index_dir),
            embeddings=self.embeddings,
            allow_dangerous_deserialization=True,
        )

        return self.vector_store

    # ======================================
    # INITIALIZE VECTOR STORE
    # ======================================

    def initialize(self, force_rebuild=False) -> FAISS:

        if force_rebuild:

            return self.build_index()

        if self.index_is_current():

            return self.load_index()

        return self.build_index()

    # ======================================
    # GET VECTOR STORE
    # ======================================

    def get_vector_store(self) -> FAISS:

        if self.vector_store is None:

            self.initialize()

        return self.vector_store

    # ======================================
    # INDEX INFORMATION
    # ======================================

    def get_stats(self) -> dict:

        store = self.get_vector_store()

        return {
            "document_count": store.index.ntotal,
            "embedding_dimensions": store.index.d,
            "embedding_model": settings.embedding_model,
            "index_directory": str(self.index_dir),
        }


@lru_cache(maxsize=1)
def get_vector_store_service():

    return VectorStoreService()
