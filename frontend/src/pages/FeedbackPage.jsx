import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { ThemeToggle } from "../theme";

function formatDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

function AiEvaluation({ evaluation }) {
  if (!evaluation) {
    return <p className="feedback-empty">No AI evaluation recorded for this prompt.</p>;
  }

  return (
    <div className="feedback-section-body">
      <div className="evaluation-scores">
        <div className="evaluation-score">
          <span>Prompt quality</span>
          <strong>{evaluation.prompt_quality_score ?? "—"}/10</strong>
        </div>
        <div className="evaluation-score">
          <span>Answer quality</span>
          <strong>{evaluation.answer_quality_score ?? "—"}/10</strong>
        </div>
        <div className="evaluation-score">
          <span>Faithfulness</span>
          <strong>{evaluation.faithfulness_score ?? "—"}/10</strong>
        </div>
      </div>
      {evaluation.prompt_feedback && (
        <p className="evaluation-note">
          <strong>Prompt feedback:</strong> {evaluation.prompt_feedback}
        </p>
      )}
      {evaluation.answer_feedback && (
        <p className="evaluation-note">
          <strong>Answer feedback:</strong> {evaluation.answer_feedback}
        </p>
      )}
    </div>
  );
}

function HumanFeedbackList({ feedback }) {
  if (!feedback?.length) {
    return <p className="feedback-empty">No human feedback yet.</p>;
  }

  return (
    <div className="human-feedback-list">
      {feedback.map((item) => (
        <div key={item.id} className="human-feedback-item">
          <div className="human-feedback-header">
            <span className="human-stars">
              {"★".repeat(item.rating)}
              {"☆".repeat(5 - item.rating)}
            </span>
            <span className="human-feedback-date">{formatDate(item.created_at)}</span>
          </div>
          {item.comment ? (
            <p className="human-feedback-comment">{item.comment}</p>
          ) : (
            <p className="feedback-empty-inline">No comment provided.</p>
          )}
        </div>
      ))}
    </div>
  );
}

export default function FeedbackPage() {
  const { projectId } = useParams();
  const [project, setProject] = useState(null);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!projectId) return;
    setLoading(true);
    Promise.all([api.getProject(projectId), api.listProjectFeedback(projectId)])
      .then(([projectData, feedbackData]) => {
        setProject(projectData);
        setRecords(feedbackData);
      })
      .finally(() => setLoading(false));
  }, [projectId]);

  return (
    <div className="feedback-page">
      <header className="feedback-page-header">
        <div>
          <Link to={`/projects/${projectId}`} className="feedback-back-link">
            ← Back to project
          </Link>
          <h1>Prompt feedback</h1>
          <p>
            {project?.name || "Project"} · {records.length} interaction(s)
          </p>
        </div>
        <div className="feedback-page-actions">
          <ThemeToggle />
        </div>
      </header>

      <main className="feedback-page-body">
        {loading && <div className="feedback-empty">Loading feedback...</div>}

        {!loading && records.length === 0 && (
          <div className="feedback-empty-state">
            <h2>No feedback yet</h2>
            <p>Ask questions in a conversation to generate AI and human feedback here.</p>
            <Link to={`/projects/${projectId}`} className="btn btn-primary">
              Go to project
            </Link>
          </div>
        )}

        {!loading &&
          records.map((record) => (
            <article key={record.interaction_id} className="feedback-card">
              <div className="feedback-card-header">
                <span>{formatDate(record.created_at)}</span>
                <span>Prompt {record.prompt_version || "v1"}</span>
              </div>

              <section className="feedback-block">
                <h3>Question</h3>
                <p className="feedback-question">{record.question}</p>
              </section>

              <section className="feedback-block">
                <h3>Answer</h3>
                <p className="feedback-answer">{record.answer}</p>
              </section>

              <section className="feedback-block">
                <h3>AI feedback</h3>
                <AiEvaluation evaluation={record.ai_evaluation} />
              </section>

              <section className="feedback-block">
                <h3>Human feedback</h3>
                <HumanFeedbackList feedback={record.human_feedback} />
              </section>
            </article>
          ))}
      </main>
    </div>
  );
}
