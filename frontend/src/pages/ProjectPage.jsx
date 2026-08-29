import { useEffect, useState } from "react";

import { Link, useNavigate, useParams } from "react-router-dom";

import ReactMarkdown from "react-markdown";

import { api } from "../api";



function EvaluationPanel({ evaluation }) {
  if (!evaluation) return null;

  const scores = [
    { label: "Prompt quality", value: evaluation.prompt_quality_score },
    { label: "Answer quality", value: evaluation.answer_quality_score },
    { label: "Faithfulness", value: evaluation.faithfulness_score },
  ];

  return (
    <div className="evaluation-panel">
      <div className="evaluation-title">Prompt & answer evaluation (LLM judge)</div>
      <div className="evaluation-scores">
        {scores.map((score) => (
          <div key={score.label} className="evaluation-score">
            <span>{score.label}</span>
            <strong>{score.value ?? "—"}/10</strong>
          </div>
        ))}
      </div>
      {evaluation.prompt_feedback && (
        <p className="evaluation-note">
          <strong>Prompt:</strong> {evaluation.prompt_feedback}
        </p>
      )}
      {evaluation.answer_feedback && (
        <p className="evaluation-note">
          <strong>Answer:</strong> {evaluation.answer_feedback}
        </p>
      )}
    </div>
  );
}

function FeedbackRow({ projectId, interactionId }) {
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");
  const [submitted, setSubmitted] = useState(false);

  async function submit(value) {
    if (!value) return;
    setRating(value);
    await api.submitFeedback(projectId, interactionId, value, comment.trim());
    setSubmitted(true);
  }

  return (
    <div className="feedback-row-wrap">
      <div className="feedback-row">
        {[1, 2, 3, 4, 5].map((value) => (
          <button
            key={value}
            className={`star-btn ${rating >= value ? "active" : ""}`}
            onClick={() => submit(value)}
            disabled={submitted}
          >
            ★
          </button>
        ))}
        <span style={{ color: "var(--muted)", fontSize: "0.875rem" }}>
          {submitted ? "Thanks for your feedback!" : "Rate this answer"}
        </span>
      </div>
      {!submitted && (
        <textarea
          className="feedback-comment-input"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Optional comment about this prompt or answer..."
          rows={2}
        />
      )}
    </div>
  );
}



function ChatPanel({ projectId, chatId }) {

  const [chat, setChat] = useState(null);

  const [question, setQuestion] = useState("");

  const [loading, setLoading] = useState(false);



  useEffect(() => {

    if (!chatId) return;

    api.getChat(chatId).then(setChat);

  }, [chatId]);



  async function handleAsk(event) {

    event.preventDefault();

    if (!question.trim() || loading) return;



    setLoading(true);

    try {

      await api.ask(projectId, chatId, question.trim());

      setQuestion("");

      const updated = await api.getChat(chatId);

      setChat(updated);

    } catch (error) {

      alert(error.message);

    } finally {

      setLoading(false);

    }

  }



  if (!chatId) {

    return (

      <div className="empty-state">

        <h2>No conversations yet</h2>

        <p>Start your first conversation in this project to analyze documents and get insights from your AI assistant.</p>

      </div>

    );

  }



  return (

    <>

      <div className="center-body">

        <div className="chat-thread">

          {chat?.messages?.map((message) => (

            <div key={message.id} className={`message ${message.role}`}>

              <ReactMarkdown>{message.content}</ReactMarkdown>
              {message.role === "assistant" && message.evaluation && (
                <EvaluationPanel evaluation={message.evaluation} />
              )}
              {message.role === "assistant" && message.interaction_id && (
                <FeedbackRow projectId={projectId} interactionId={message.interaction_id} />
              )}

            </div>

          ))}

          {loading && (
            <div className="message assistant thinking">
              <div>AI is thinking...</div>
              <div style={{ fontSize: "0.875rem", marginTop: 6 }}>
                Check the backend terminal for live steps: retrieve → generate → evaluate
              </div>
            </div>
          )}

        </div>

      </div>

      <form className="chat-input-row" onSubmit={handleAsk}>

        <input

          value={question}

          onChange={(e) => setQuestion(e.target.value)}

          placeholder="Ask a question about your documents..."

          disabled={loading}

        />

        <button className="btn btn-primary" type="submit" disabled={loading}>

          Send

        </button>

      </form>

    </>

  );

}



function SettingsPanel({ project, onSaved }) {

  const [description, setDescription] = useState(project?.description || "");

  const [retrievalK, setRetrievalK] = useState(project?.settings?.retrieval_k ?? 3);

  const [runEvaluation, setRunEvaluation] = useState(project?.settings?.run_evaluation ?? true);

  const [saving, setSaving] = useState(false);



  useEffect(() => {

    setDescription(project?.description || "");

    setRetrievalK(project?.settings?.retrieval_k ?? 3);

    setRunEvaluation(project?.settings?.run_evaluation ?? true);

  }, [project]);



  async function handleSave(event) {

    event.preventDefault();

    setSaving(true);

    try {

      const updated = await api.updateProjectSettings(project.id, {

        description,

        retrieval_k: Number(retrievalK),

        run_evaluation: runEvaluation,

      });

      onSaved(updated);

    } finally {

      setSaving(false);

    }

  }



  return (

    <form onSubmit={handleSave} style={{ display: "grid", gap: 14 }}>

      <label>

        <div style={{ marginBottom: 6 }}>Project description</div>

        <input

          value={description}

          onChange={(e) => setDescription(e.target.value)}

          placeholder="What kind of docs live in this project?"

          style={{ width: "100%" }}

        />

      </label>

      <label>

        <div style={{ marginBottom: 6 }}>Retrieved chunks per question (k)</div>

        <input

          type="number"

          min="1"

          max="10"

          value={retrievalK}

          onChange={(e) => setRetrievalK(e.target.value)}

          style={{ width: "100%" }}

        />

      </label>

      <label style={{ display: "flex", gap: 8, alignItems: "center" }}>

        <input

          type="checkbox"

          checked={runEvaluation}

          onChange={(e) => setRunEvaluation(e.target.checked)}

        />

        Run LLM-as-judge evaluation after each answer

      </label>

      <button className="btn btn-primary" type="submit" disabled={saving}>

        {saving ? "Saving..." : "Save settings"}

      </button>

    </form>

  );

}



function KnowledgePanel({ projectId, project, onProjectUpdate }) {

  const navigate = useNavigate();

  const [documents, setDocuments] = useState([]);

  const [activeTab, setActiveTab] = useState("documents");

  const [uploading, setUploading] = useState(false);



  useEffect(() => {

    if (!projectId) return;

    api.listDocuments(projectId).then(setDocuments);

    const interval = setInterval(() => api.listDocuments(projectId).then(setDocuments), 3000);

    return () => clearInterval(interval);

  }, [projectId]);



  async function handleUpload(event) {

    const files = Array.from(event.target.files || []);

    if (!files.length) return;



    setUploading(true);

    try {

      let lastDocument = null;

      for (const file of files) {

        lastDocument = await api.uploadDocument(projectId, file);

      }

      const updated = await api.listDocuments(projectId);

      setDocuments(updated);

      if (lastDocument && files.length === 1) {

        navigate(`/projects/${projectId}/documents/${lastDocument.id}`);

      }

    } catch (error) {

      alert(error.message);

    } finally {

      setUploading(false);

      event.target.value = "";

    }

  }



  return (

    <aside className="knowledge-panel">

      <h3>Knowledge Base</h3>

      <div className="tabs">

        <div className={`tab ${activeTab === "documents" ? "active" : ""}`} onClick={() => setActiveTab("documents")}>

          Documents

        </div>

        <div className={`tab ${activeTab === "settings" ? "active" : ""}`} onClick={() => setActiveTab("settings")}>

          Settings

        </div>

      </div>



      {activeTab === "documents" ? (

        <>

          <label className="upload-zone">

            <input type="file" accept=".pdf" multiple hidden onChange={handleUpload} disabled={uploading} />

            <div>{uploading ? "Uploading..." : "Drop files or click to upload"}</div>

            <div style={{ fontSize: "0.875rem", marginTop: 8 }}>PDF · Multiple files supported</div>

          </label>



          <div>

            <h4>Sources</h4>

            <div className="source-list">

              {documents.map((doc) => (

                <div

                  key={doc.id}

                  className="source-card"

                  onClick={() => navigate(`/projects/${projectId}/documents/${doc.id}`)}

                >

                  <div className="filename">{doc.filename}</div>

                  <div className="status">{doc.status} · {doc.current_step}</div>

                </div>

              ))}

              {documents.length === 0 && <div style={{ color: "var(--muted)" }}>No documents uploaded yet.</div>}

            </div>

          </div>

        </>

      ) : (

        <SettingsPanel project={project} onSaved={onProjectUpdate} />

      )}

    </aside>

  );

}



export default function ProjectPage() {

  const { projectId, chatId } = useParams();

  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);

  const [project, setProject] = useState(null);

  const [chats, setChats] = useState([]);



  useEffect(() => {

    api.listProjects().then(async (items) => {

      setProjects(items);

      if (!projectId && items.length > 0) {

        navigate(`/projects/${items[0].id}`);

      }

    });

  }, [projectId, navigate]);



  useEffect(() => {

    if (!projectId) return;

    api.getProject(projectId).then(setProject);

    api.listChats(projectId).then(setChats);

  }, [projectId, chatId]);



  async function createProject() {

    const name = prompt("Project name?");

    if (!name) return;

    const created = await api.createProject(name);

    setProjects((prev) => [...prev, created]);

    navigate(`/projects/${created.id}`);

  }



  async function startChat() {

    const chat = await api.createChat(projectId);

    navigate(`/projects/${projectId}/chats/${chat.id}`);

  }



  return (

    <div className="app-shell">

      <aside className="sidebar panel">

        <div className="brand">OpenSlate</div>

        <button className="btn btn-primary" onClick={createProject}>+ New project</button>

        <div className="nav-item">Projects</div>

        <div className="project-list">

          {projects.map((item) => (

            <Link

              key={item.id}

              to={`/projects/${item.id}`}

              className={`nav-item ${item.id === projectId ? "active" : ""}`}

              style={{ textDecoration: "none" }}

            >

              {item.name}

            </Link>

          ))}

        </div>



        {projectId && (

          <>

            <div className="nav-item" style={{ marginTop: 16 }}>Conversations</div>

            <div className="project-list">

              {chats.map((chat) => (

                <Link

                  key={chat.id}

                  to={`/projects/${projectId}/chats/${chat.id}`}

                  className={`nav-item ${chat.id === chatId ? "active" : ""}`}

                  style={{ textDecoration: "none" }}

                >

                  {chat.title}

                </Link>

              ))}

              {chats.length === 0 && (

                <div style={{ color: "var(--muted)", fontSize: "0.875rem", padding: "0 12px" }}>

                  No chats yet

                </div>

              )}

            </div>

            <Link
              to={`/projects/${projectId}/feedback`}
              className="nav-item"
              style={{ textDecoration: "none", marginTop: 16 }}
            >
              Prompt feedback
            </Link>
          </>

        )}

      </aside>



      <main className="center-panel">

        <div className="center-header">

          <div>

            <h2 style={{ margin: 0 }}>{project?.name || "Project"}</h2>

            <div style={{ color: "var(--muted)" }}>{project?.description || "Upload docs, then chat with your knowledge base."}</div>

          </div>

          <button className="btn btn-primary" onClick={startChat} disabled={!projectId}>

            + New conversation

          </button>

        </div>

        <ChatPanel projectId={projectId} chatId={chatId} />

      </main>



      {projectId && (

        <KnowledgePanel

          projectId={projectId}

          project={project}

          onProjectUpdate={setProject}

        />

      )}

    </div>

  );

}


