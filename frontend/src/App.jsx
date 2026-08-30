import { Routes, Route, Navigate } from "react-router-dom";
import ProjectPage from "./pages/ProjectPage";
import PipelinePage from "./pages/PipelinePage";
import FeedbackPage from "./pages/FeedbackPage";
import InsightsPage from "./pages/InsightsPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/projects" replace />} />
      <Route path="/projects" element={<ProjectPage />} />
      <Route path="/projects/:projectId" element={<ProjectPage />} />
      <Route path="/projects/:projectId/chats/:chatId" element={<ProjectPage />} />
      <Route path="/projects/:projectId/feedback" element={<FeedbackPage />} />
      <Route path="/projects/:projectId/insights" element={<InsightsPage />} />
      <Route path="/projects/:projectId/documents/:documentId" element={<PipelinePage />} />
    </Routes>
  );
}
