const API_BASE = "/api";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || "Request failed");
  }
  return response.json();
}

export const api = {
  health: () => request("/health"),
  listProjects: () => request("/projects"),
  createProject: (name, description = "") =>
    request("/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, description }),
    }),
  getProject: (id) => request(`/projects/${id}`),
  listDocuments: (projectId) => request(`/projects/${projectId}/documents`),
  uploadDocument: (projectId, file) => {
    const form = new FormData();
    form.append("file", file);
    return request(`/projects/${projectId}/documents`, { method: "POST", body: form });
  },
  getDocument: (documentId) => request(`/documents/${documentId}`),
  getDocumentChunks: (documentId) => request(`/documents/${documentId}/chunks`),
  listChats: (projectId) => request(`/projects/${projectId}/chats`),
  createChat: (projectId, title = "New conversation") =>
    request(`/projects/${projectId}/chats`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }),
  getChat: (chatId) => request(`/chats/${chatId}`),
  ask: (projectId, chatId, question, runEvaluation = true) =>
    request(`/projects/${projectId}/chats/${chatId}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, run_evaluation: runEvaluation }),
    }),
  updateProjectSettings: (projectId, settings) =>
    request(`/projects/${projectId}/settings`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    }),
  submitFeedback: (projectId, interactionId, rating, comment = "") =>
    request(`/projects/${projectId}/interactions/${interactionId}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rating, comment }),
    }),
  listProjectFeedback: (projectId) => request(`/projects/${projectId}/feedback`),
};
