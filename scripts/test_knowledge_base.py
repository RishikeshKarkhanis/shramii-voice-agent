from collections import Counter

from app.services.knowledge_base import KnowledgeBase


def main():

    kb = KnowledgeBase()

    documents = kb.load_documents()

    chunks = kb.split_documents(documents)

    print("=" * 60)
    print("KNOWLEDGE BASE VERIFICATION")
    print("=" * 60)

    print("Documents loaded:", len(documents))
    print("Chunks generated:", len(chunks))

    print("\nCHUNKS BY SOURCE:")

    counts = Counter(chunk.metadata["source"] for chunk in chunks)

    for source, count in counts.items():

        print(f"{source}: {count}")

    print("\nGENERATED CHUNKS:")

    for chunk in chunks:

        print("-" * 60)

        print("Chunk ID:", chunk.metadata["chunk_id"])

        print("Source:", chunk.metadata["source"])

        print("Section:", chunk.metadata.get("section", "Introduction"))

        print("Characters:", len(chunk.page_content))

        print("\nContent:")
        print(chunk.page_content)

    # Verification

    assert len(documents) == 3

    assert len(chunks) > len(documents)

    assert all(chunk.page_content.strip() for chunk in chunks)

    assert all("source" in chunk.metadata for chunk in chunks)

    assert len({chunk.metadata["chunk_id"] for chunk in chunks}) == len(chunks)

    assert any("599" in chunk.page_content for chunk in chunks)

    print("\n" + "=" * 60)

    print("ALL KNOWLEDGE BASE CHECKS PASSED")


if __name__ == "__main__":

    main()
