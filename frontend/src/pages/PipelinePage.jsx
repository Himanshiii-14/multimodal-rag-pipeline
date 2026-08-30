import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { ThemeToggle } from "../theme";

const STEPS = [
  { id: "upload", label: "Upload" },
  { id: "queued", label: "Queued" },
  { id: "partitioning", label: "Partitioning" },
  { id: "chunking", label: "Chunking" },
  { id: "summarisation", label: "Summarisation" },
  { id: "vectorization", label: "Vectorization & Storage" },
  { id: "view_chunks", label: "View Chunks" },
];

function StepContent({ step, document }) {
  const stepData = document.steps?.[step.id] || { status: "pending", data: {} };

  if (step.id === "queued") {
    const stats = stepData.data || {};
    if (stepData.status === "running") {
      return (
        <div className="status-card">
          <div className="status-icon">○</div>
          <h3>Queued</h3>
          <p>{stats.message || "Waiting for another document to finish processing."}</p>
          {stats.position ? (
            <div className="stats-grid">
              <div className="stat-row">
                <span>Queue position</span>
                <strong>{stats.position}</strong>
              </div>
            </div>
          ) : null}
        </div>
      );
    }
    if (stepData.status === "completed") {
      return (
        <div className="status-card success">
          <div className="status-icon">✓</div>
          <h3>Queued</h3>
          <p>Document moved out of queue and processing started.</p>
        </div>
      );
    }
  }

  if (step.id === "partitioning" && stepData.status === "completed") {
    const stats = stepData.data || {};
    return (
      <div className="status-card success">
        <div className="status-icon">✓</div>
        <h3>Elements discovered</h3>
        <div className="stats-grid">
          <div className="stat-row">
            <span>Text sections</span>
            <strong>{stats.text_sections || 0}</strong>
          </div>
          <div className="stat-row">
            <span>Tables</span>
            <strong>{stats.tables || 0}</strong>
          </div>
          <div className="stat-row">
            <span>Images</span>
            <strong>{stats.images || 0}</strong>
          </div>
          <div className="stat-row">
            <span>Titles/Headers</span>
            <strong>{stats.titles_headers || 0}</strong>
          </div>
          <div className="stat-row">
            <span>Other elements</span>
            <strong>{stats.other_elements || 0}</strong>
          </div>
        </div>
        <div className="status-ok">Step completed</div>
      </div>
    );
  }

  if (step.id === "chunking" && stepData.status === "completed") {
    const stats = stepData.data || {};
    return (
      <div className="status-card success">
        <div className="status-icon">✓</div>
        <h3>Chunking</h3>
        <p>
          {stats.atomic_elements} atomic elements → {stats.chunks_created} chunks
          created
        </p>
        <div className="stats-grid">
          <div className="stat-row">
            <span>Average chunk size</span>
            <strong>{stats.average_chunk_size} characters</strong>
          </div>
        </div>
        <div className="status-ok">Step completed</div>
      </div>
    );
  }

  if (step.id === "summarisation") {
    const stats = stepData.data || {};
    if (stepData.status === "running") {
      return (
        <div className="progress-box">
          <div className="progress-label">Summarising progress</div>
          <div className="progress-count">
            {stats.processed || 0} / {stats.total || 0}
          </div>
          <p className="muted">Creating AI summaries for images and tables</p>
          <button className="btn btn-primary" disabled>
            Processing...
          </button>
        </div>
      );
    }
    if (stepData.status === "completed") {
      return (
        <div className="status-card success">
          <div className="status-icon">✓</div>
          <h3>Summarisation complete</h3>
          <p>{stats.total} chunks processed with AI summaries where needed.</p>
        </div>
      );
    }
  }

  if (step.id === "view_chunks" && document.chunks?.length > 0) {
    return <ChunkViewer chunks={document.chunks} />;
  }

  if (stepData.status === "completed") {
    return (
      <div className="status-card success">
        <div className="status-icon">✓</div>
        <h3>{step.label}</h3>
        <p>Step completed successfully.</p>
      </div>
    );
  }

  if (stepData.status === "running") {
    return (
      <div className="status-card">
        <div className="status-icon">…</div>
        <h3>{step.label}</h3>
        <p>Processing...</p>
      </div>
    );
  }

  if (stepData.status === "failed") {
    return (
      <div className="status-card failed">
        <div className="status-icon">✕</div>
        <h3>{step.label} failed</h3>
        <p>{stepData.data?.error || document.error}</p>
      </div>
    );
  }

  return (
    <div className="status-card">
      <div className="status-icon">○</div>
      <h3>{step.label}</h3>
      <p>Waiting to start...</p>
    </div>
  );
}

function ChunkViewer({ chunks }) {
  const [filter, setFilter] = useState("all");
  const [selectedId, setSelectedId] = useState(chunks[0]?.id);
  const [view, setView] = useState("summary");

  const filtered = useMemo(() => {
    if (filter === "all") return chunks;
    return chunks.filter((chunk) => chunk.type === filter);
  }, [chunks, filter]);

  const selected = filtered.find((chunk) => chunk.id === selectedId) || filtered[0];

  return (
    <div className="chunk-layout">
      <div>
        <div className="chunk-layout-header">
          <h3>Content chunks</h3>
          <span className="muted-sm">
            {filtered.length} of {chunks.length} chunks
          </span>
        </div>
        <div className="filters">
          {["all", "text", "image", "table"].map((item) => (
            <button
              key={item}
              type="button"
              className={`filter-btn ${filter === item ? "active" : ""}`}
              onClick={() => setFilter(item)}
            >
              {item[0].toUpperCase() + item.slice(1)}
            </button>
          ))}
        </div>
        <div className="chunk-list">
          {filtered.map((chunk) => (
            <div
              key={chunk.id}
              className={`chunk-card ${selected?.id === chunk.id ? "active" : ""}`}
              onClick={() => setSelectedId(chunk.id)}
            >
              <span className={`badge ${chunk.type}`}>{chunk.type}</span>
              <span className="muted-sm">{chunk.char_count} chars</span>
              <p className="chunk-preview">{chunk.preview}</p>
            </div>
          ))}
        </div>
      </div>

      <aside className="pipeline-side">
        <h3>Detail inspector</h3>
        <div className="tabs" style={{ marginBottom: 12 }}>
          <div
            className={`tab ${view === "summary" ? "active" : ""}`}
            onClick={() => setView("summary")}
          >
            Summary
          </div>
          <div
            className={`tab ${view === "original" ? "active" : ""}`}
            onClick={() => setView("original")}
          >
            Original
          </div>
        </div>
        {selected && (
          <>
            <div className="inspector-block">
              <h4>{view === "summary" ? "Searchable description" : "Original text"}</h4>
              <div className="inspector-text">
                {view === "summary" ? selected.summary : selected.original_text}
              </div>
            </div>
            {selected.images_base64?.length > 0 && (
              <div className="inspector-block">
                <h4>Images ({selected.images_base64.length})</h4>
                <div className="thumbnail-grid">
                  {selected.images_base64.map((img, index) => (
                    <img
                      key={index}
                      src={`data:image/jpeg;base64,${img}`}
                      alt={`Chunk visual ${index + 1}`}
                    />
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </aside>
    </div>
  );
}

export default function PipelinePage() {
  const { projectId, documentId } = useParams();
  const navigate = useNavigate();
  const [document, setDocument] = useState(null);
  const [activeStep, setActiveStep] = useState("upload");
  const [followProgress, setFollowProgress] = useState(true);

  useEffect(() => {
    if (!documentId) return;

    async function refresh() {
      const data = await api.getDocument(documentId);
      setDocument((prev) => {
        if (followProgress) {
          if (data.status === "processing") {
            setActiveStep(data.current_step || "upload");
          } else if (data.status === "completed" && prev?.status !== "completed") {
            setActiveStep("view_chunks");
          }
        }
        return data;
      });
    }

    refresh();
    const interval = setInterval(refresh, 2000);
    return () => clearInterval(interval);
  }, [documentId, followProgress]);

  useEffect(() => {
    setFollowProgress(true);
    setActiveStep("upload");
  }, [documentId]);

  if (!document) {
    return <div className="pipeline-shell">Loading pipeline...</div>;
  }

  const currentStep = STEPS.find((step) => step.id === activeStep) || STEPS[0];

  return (
    <div className="pipeline-shell">
      <div className="pipeline-topbar">
        <Link to={`/projects/${projectId}`} className="pipeline-back">
          ← Back to project
        </Link>
        <ThemeToggle />
      </div>

      <div className="pipeline-header">
        <h2>{document.filename}</h2>
        <div className="pipeline-subtitle">Processing pipeline</div>
        <div className="pipeline-steps">
          {STEPS.map((step) => {
            const status = document.steps?.[step.id]?.status || "pending";
            return (
              <div
                key={step.id}
                className={`step-tab ${step.id === activeStep ? "active" : ""} ${
                  status === "completed" ? "completed" : ""
                } ${status === "running" ? "running" : ""}`}
                onClick={() => {
                  setFollowProgress(false);
                  setActiveStep(step.id);
                }}
              >
                {step.label}
              </div>
            );
          })}
        </div>
        <div className="pipeline-toolbar">
          <button
            type="button"
            className={`btn btn-ghost ${followProgress ? "active-toggle" : ""}`}
            onClick={() => setFollowProgress(true)}
          >
            Follow live progress
          </button>
          {!followProgress && (
            <span className="muted-sm">
              Viewing {currentStep.label} — click any tab freely
            </span>
          )}
        </div>
      </div>

      <div className="pipeline-content">
        <div className="pipeline-main">
          <h3>{currentStep.label}</h3>
          <StepContent step={currentStep} document={document} />
        </div>
        <aside className="pipeline-side">
          <h3>Detail inspector</h3>
          <p className="muted">
            Status: <strong>{document.status}</strong>
          </p>
          <p className="muted">
            Current step: <strong>{document.current_step}</strong>
          </p>
          {document.status === "completed" && (
            <button
              className="btn btn-primary"
              onClick={() => navigate(`/projects/${projectId}`)}
            >
              Start chatting
            </button>
          )}
        </aside>
      </div>
    </div>
  );
}
