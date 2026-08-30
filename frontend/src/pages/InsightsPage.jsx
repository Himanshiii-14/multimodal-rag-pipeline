import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { ThemeToggle } from "../theme";

export default function InsightsPage() {
  const { projectId } = useParams();
  const [project, setProject] = useState(null);
  const [insights, setInsights] = useState(null);
  const [evalReport, setEvalReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [runningEval, setRunningEval] = useState(false);

  useEffect(() => {
    if (!projectId) return;
    setLoading(true);
    Promise.all([api.getProject(projectId), api.getInsights(projectId)])
      .then(([projectData, insightsData]) => {
        setProject(projectData);
        setInsights(insightsData);
      })
      .finally(() => setLoading(false));
  }, [projectId]);

  async function handleRunEvals() {
    setRunningEval(true);
    try {
      const report = await api.runEvals(projectId, true, 5);
      setEvalReport(report);
      const refreshed = await api.getInsights(projectId);
      setInsights(refreshed);
    } catch (error) {
      alert(error.message);
    } finally {
      setRunningEval(false);
    }
  }

  return (
    <div className="feedback-page">
      <header className="feedback-page-header">
        <div>
          <Link to={`/projects/${projectId}`} className="feedback-back-link">
            ← Back to project
          </Link>
          <h1>Quality insights</h1>
          <p>
            {project?.name || "Project"} · rubric, feedback, prompts, and offline evals
          </p>
        </div>
        <div className="feedback-page-actions">
          <ThemeToggle />
          <button
            className="btn btn-primary"
            onClick={handleRunEvals}
            disabled={runningEval}
          >
            {runningEval ? "Running evals..." : "Run offline evals"}
          </button>
        </div>
      </header>

      <main className="feedback-page-body">
        {loading && <div className="feedback-empty">Loading insights...</div>}

        {!loading && insights && (
          <>
            <section className="feedback-card">
              <h3>Live quality signals</h3>
              <div className="evaluation-scores" style={{ marginTop: 12 }}>
                <div className="evaluation-score">
                  <span>Interactions</span>
                  <strong>{insights.interaction_count}</strong>
                </div>
                <div className="evaluation-score">
                  <span>Avg prompt quality</span>
                  <strong>{insights.avg_prompt_quality ?? "—"}</strong>
                </div>
                <div className="evaluation-score">
                  <span>Avg answer quality</span>
                  <strong>{insights.avg_answer_quality ?? "—"}</strong>
                </div>
                <div className="evaluation-score">
                  <span>Avg faithfulness</span>
                  <strong>{insights.avg_faithfulness ?? "—"}</strong>
                </div>
                <div className="evaluation-score">
                  <span>Avg human rating</span>
                  <strong>{insights.avg_human_rating ?? "—"}</strong>
                </div>
                <div className="evaluation-score">
                  <span>Blocked by guardrails</span>
                  <strong>{insights.blocked_count}</strong>
                </div>
              </div>
              <p className="evaluation-note" style={{ marginTop: 12 }}>
                <strong>Recommendation:</strong> {insights.recommendation}
              </p>
              <p className="evaluation-note">
                Prompt versions: {JSON.stringify(insights.prompt_versions)}
              </p>
            </section>

            <section className="feedback-card">
              <h3>How to use this page</h3>
              <ul className="insights-list">
                <li>
                  <strong>Rubric</strong> — scoring criteria (prompt/answer/faithfulness,
                  JD match)
                </li>
                <li>
                  <strong>Online eval</strong> — LLM judge after each chat answer
                </li>
                <li>
                  <strong>Human feedback</strong> — stars + comments on Prompt feedback
                </li>
                <li>
                  <strong>Offline evals</strong> — fixed test set in{" "}
                  <code>data/eval_cases.json</code>; run after changing prompts/models
                </li>
              </ul>
            </section>
          </>
        )}

        {evalReport && (
          <section className="feedback-card">
            <h3>Latest offline eval report</h3>
            <div className="evaluation-scores" style={{ marginTop: 12 }}>
              <div className="evaluation-score">
                <span>Pass rate</span>
                <strong>{(evalReport.pass_rate * 100).toFixed(0)}%</strong>
              </div>
              <div className="evaluation-score">
                <span>Passed</span>
                <strong>
                  {evalReport.passed}/{evalReport.total}
                </strong>
              </div>
              <div className="evaluation-score">
                <span>Avg faithfulness</span>
                <strong>{evalReport.avg_faithfulness ?? "—"}</strong>
              </div>
            </div>
            <div className="human-feedback-list" style={{ marginTop: 16 }}>
              {evalReport.cases?.map((item) => (
                <div key={item.case_id} className="human-feedback-item">
                  <div className="human-feedback-header">
                    <strong>
                      {item.passed ? "Pass" : "Fail"} · {item.case_id}
                    </strong>
                    <span className="muted-sm">
                      keyword hit {(item.keyword_hit_rate * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="human-feedback-comment">
                    <strong>Q:</strong> {item.question}
                  </p>
                  <p className="human-feedback-comment">
                    <strong>A:</strong> {item.answer.slice(0, 280)}
                    {item.answer.length > 280 ? "..." : ""}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
