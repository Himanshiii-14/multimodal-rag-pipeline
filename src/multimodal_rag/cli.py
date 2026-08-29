"""CLI entry point for the multimodal RAG pipeline."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from dotenv import load_dotenv

from multimodal_rag import ChromaVectorStore, IngestionPipeline, QueryPipeline, Settings


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Multimodal RAG pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest", help="Ingest a PDF into the vector store")
    ingest_parser.add_argument("pdf_path", help="Path to the PDF file")
    ingest_parser.add_argument(
        "--persist-directory",
        default=None,
        help="Directory for ChromaDB persistence",
    )
    ingest_parser.add_argument(
        "--export-path",
        default=None,
        help="Optional path to export processed chunks as JSON",
    )

    ask_parser = subparsers.add_parser("ask", help="Ask a question against the vector store")
    ask_parser.add_argument("question", help="Question to ask")
    ask_parser.add_argument(
        "--persist-directory",
        default=None,
        help="Directory for ChromaDB persistence",
    )
    ask_parser.add_argument(
        "--k",
        type=int,
        default=None,
        help="Number of chunks to retrieve",
    )
    ask_parser.add_argument(
        "--skip-evaluation",
        action="store_true",
        help="Skip LLM-as-judge evaluation",
    )

    feedback_parser = subparsers.add_parser(
        "feedback",
        help="Submit user feedback for an interaction",
    )
    feedback_parser.add_argument("interaction_id", help="Interaction ID from ask()")
    feedback_parser.add_argument(
        "--rating",
        type=int,
        required=True,
        help="Rating from 1 to 5",
    )
    feedback_parser.add_argument(
        "--comment",
        default="",
        help="Optional feedback comment",
    )
    feedback_parser.add_argument(
        "--persist-directory",
        default=None,
        help="Directory for ChromaDB persistence (needed to init pipeline stores)",
    )

    args = parser.parse_args()
    settings = Settings()

    if args.command == "ingest":
        pipeline = IngestionPipeline(settings=settings)
        pipeline.run(
            pdf_path=args.pdf_path,
            persist_directory=args.persist_directory,
            export_path=args.export_path,
        )
        return

    if args.command == "ask":
        vector_store = ChromaVectorStore.load(
            persist_directory=args.persist_directory,
            settings=settings,
        )
        query_pipeline = QueryPipeline(vector_store=vector_store, settings=settings)
        result = query_pipeline.ask(
            question=args.question,
            k=args.k,
            run_evaluation=not args.skip_evaluation,
        )
        print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
        return

    if args.command == "feedback":
        vector_store = ChromaVectorStore.load(
            persist_directory=args.persist_directory,
            settings=settings,
        )
        query_pipeline = QueryPipeline(vector_store=vector_store, settings=settings)
        feedback = query_pipeline.submit_feedback(
            interaction_id=args.interaction_id,
            rating=args.rating,
            comment=args.comment,
        )
        print(json.dumps(feedback.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
