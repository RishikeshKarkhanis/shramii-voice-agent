import argparse
import json

from time import perf_counter

from app.services.vector_store import VectorStoreService


def main():

    parser = argparse.ArgumentParser(description="Build Shramii FAISS index")

    parser.add_argument(
        "--rebuild", action="store_true", help="Force regeneration of embeddings"
    )

    args = parser.parse_args()

    service = VectorStoreService()

    print("=" * 60)
    print("SHRAMII FAISS INDEX")
    print("=" * 60)

    if args.rebuild:

        print("Forcing index rebuild...")

    elif service.index_is_current():

        print("Loading existing FAISS index...")

    else:

        print("Generating knowledge base embeddings...")

    start = perf_counter()

    service.initialize(force_rebuild=args.rebuild)

    elapsed = perf_counter() - start

    print("\nINDEX STATISTICS:")

    print(json.dumps(service.get_stats(), indent=2))

    print(f"\nTime taken: {elapsed:.2f}s")

    print("\n[PASS] Vector store initialized")


if __name__ == "__main__":

    main()
