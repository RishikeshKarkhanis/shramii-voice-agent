from pathlib import Path

from langchain_core.documents import Document

from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

BASE_DIR = Path(__file__).resolve().parents[2]

KNOWLEDGE_BASE_DIR = BASE_DIR / "data" / "knowledge_base"


class KnowledgeBase:

    def __init__(self, directory=None):

        self.directory = (
            Path(directory) if directory is not None else KNOWLEDGE_BASE_DIR
        )

        self.markdown_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "title"),
                ("##", "section"),
                ("###", "subsection"),
            ],
            strip_headers=False,
        )

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800, chunk_overlap=100
        )

    # ======================================
    # LOAD MARKDOWN FILES
    # ======================================

    def load_documents(self) -> list[Document]:

        if not self.directory.is_dir():

            raise FileNotFoundError(f"Knowledge base not found: " f"{self.directory}")

        files = sorted(self.directory.glob("*.md"))

        if not files:

            raise ValueError("Knowledge base contains no Markdown files")

        documents = []

        for file in files:

            content = file.read_text(encoding="utf-8").strip()

            if not content:
                continue

            documents.append(
                Document(
                    page_content=content,
                    metadata={"source": file.name, "category": file.stem},
                )
            )

        if not documents:

            raise ValueError("Knowledge base contains no usable content")

        return documents

    # ======================================
    # SPLIT DOCUMENTS
    # ======================================

    def split_documents(self, documents: list[Document]) -> list[Document]:

        chunks = []

        for document in documents:

            sections = self.markdown_splitter.split_text(document.page_content)

            for section in sections:

                section.metadata = {**document.metadata, **section.metadata}

                section_chunks = self.text_splitter.split_documents([section])

                chunks.extend(section_chunks)

        for index, chunk in enumerate(chunks):

            chunk.metadata["chunk_id"] = f"KB-{index + 1:03d}"

        return chunks

    # ======================================
    # BUILD KNOWLEDGE BASE
    # ======================================

    def build(self) -> list[Document]:

        documents = self.load_documents()

        chunks = self.split_documents(documents)

        if not chunks:

            raise ValueError("No knowledge base chunks generated")

        return chunks
