import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api } from "./api/client.js";
import AppShell from "./layouts/AppShell.jsx";
import OverviewPage from "./pages/OverviewPage.jsx";
import CompaniesPage from "./pages/CompaniesPage.jsx";
import CompanyDetailPage from "./pages/CompanyDetailPage.jsx";
import AnomaliesPage from "./pages/AnomaliesPage.jsx";
import AnomalyDetailPage from "./pages/AnomalyDetailPage.jsx";
import PlaceholderPage from "./pages/PlaceholderPage.jsx";

export default function App() {
  const [readiness, setReadiness] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    api
      .ready(controller.signal)
      .then((res) => setReadiness(res))
      .catch(() => setReadiness({ ready: false }));
    return () => controller.abort();
  }, []);

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell readiness={readiness} />}>
          <Route index element={<OverviewPage />} />
          <Route path="/companies" element={<CompaniesPage />} />
          <Route path="/companies/:companyId" element={<CompanyDetailPage />} />
          <Route path="/anomalies" element={<AnomaliesPage />} />
          <Route path="/anomalies/:observationId" element={<AnomalyDetailPage />} />
          <Route
            path="/data-quality"
            element={
              <PlaceholderPage
                title="Data Quality Centre"
                description="Separate review queue for the 53 quality-withheld observations, versioned corrections, and provenance coverage."
              />
            }
          />
          <Route
            path="/investigations"
            element={
              <PlaceholderPage
                title="Investigation Workspace"
                description="Editable single-user investigation workflow, review dispositions, plain-text notes, and activity history backed by SQLite."
              />
            }
          />
          <Route
            path="/research"
            element={
              <PlaceholderPage
                title="Research & Evaluation"
                description="Archived Phase 0C.2/0C.3 model comparisons, historical cases, deferred features, and methodological limitations."
              />
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
