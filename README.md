# Multimodal RAG Pipeline

Modular multimodal RAG pipeline with pluggable ingestion, retrieval, generation, evaluation, and feedback.

## Project structure

```text
src/multimodal_rag/
  ingestion/     # PDF parsing, chunking, vision enrichment
  retrieval/     # Ollama embeddings + ChromaDB
  generation/    # Answer generation
  evaluation/    # LLM-as-judge + interaction logging
  feedback/      # User feedback storage
  interfaces/    # Protocols for swapping implementations
  pipeline/      # Ingestion and query orchestration
```

## Setup

```bash
python -m venv venv
venv\Scripts\activate
pip install -e .
```

Ensure Ollama is running with these models available:

- `llama3.2-vision` (ingestion enrichment for tables/images)
- `nomic-embed-text` (embeddings)
- `llama3.2` (answer generation and LLM-as-judge evaluation)

Pull missing models with `ollama pull llama3.2`.

## Usage

### Ingest a PDF

```bash
multimodal-rag ingest docs/attention-is-all-you-need.pdf --export-path chunks_export.json
```

### Ask a question

```bash
multimodal-rag ask "What are the two main components of the Transformer architecture?"
```

Every `ask` call logs the interaction to `data/interactions.json` and runs LLM-as-judge evaluation.

### Submit user feedback

```bash
multimodal-rag feedback <interaction_id> --rating 4 --comment "Good answer"
```

Feedback is stored in `data/feedback.json`.

## Python API

```python
from dotenv import load_dotenv
from multimodal_rag import ChromaVectorStore, IngestionPipeline, QueryPipeline, Settings

load_dotenv()
settings = Settings()

# Ingestion
ingestion = IngestionPipeline(settings=settings)
vector_store, _ = ingestion.run("docs/attention-is-all-you-need.pdf")

# Query
query = QueryPipeline(vector_store=vector_store, settings=settings)
result = query.ask("What is self-attention?")
print(result.answer)

# User feedback
query.submit_feedback(result.interaction_id, rating=5, comment="Very helpful")
```

## Notebook

`multi_modal_rag.ipynb` is a thin demo that imports from the package instead of defining pipeline logic inline.

## Swapping implementations

Each layer depends on an interface in `interfaces/`:

| Layer | Default | Swap later |
|-------|---------|------------|
| Parser | `UnstructuredPdfParser` | Docling, custom parser |
| Chunker | `TitleChunker` | semantic chunker |
| Enricher | `OllamaVisionEnricher` | caption-only enricher |
| Embeddings | `OllamaEmbedder` | OpenAI embeddings |
| Vector store | `ChromaVectorStore` | Qdrant, PGVector |
| Generator | `OllamaAnswerGenerator` | GPT, Claude |
| Evaluator | `OllamaPromptEvaluator` | custom judge |
| Stores | JSON files | SQLite, Postgres |

Pass alternate implementations into `IngestionPipeline(...)` or `QueryPipeline(...)`.

## Web UI (Agent)

The project includes an OpenSlate-style web UI with:

- Project management
- PDF upload and live pipeline progress (partition → chunk → summarise → vectorize)
- Chunk inspector with summary/original views and images
- Chat agent with answer generation, LLM evaluation, and star ratings

### Run the agent

**Terminal 1 — API backend (port 8000):**

```bash
venv\Scripts\activate
pip install -e .
multimodal-rag-api
```

**Terminal 2 — Frontend (port 3000):**

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000**

### How to test

1. Create a project with **+ New project**
2. Upload a PDF from the **Knowledge Base** panel (right side)
3. Watch the **Processing Pipeline** steps update live
4. When complete, click **Start chatting** or **+ New conversation**
5. Ask a question like: *"What are the two main components of the Transformer architecture?"*
6. Rate the answer with the star feedback under the response

### Prerequisites

- Ollama running locally
- Models: `llama3.2-vision`, `nomic-embed-text`, `llama3.2`
- Node.js 18+ for the frontend

```bash
ollama pull llama3.2
ollama pull llama3.2-vision
ollama pull nomic-embed-text
```
