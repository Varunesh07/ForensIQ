import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api } from "./api/client.js";
import AppShell from "./layouts/AppShell.jsx";
import OverviewPage from "./pages/OverviewPage.jsx";
import CompaniesPage from "./pages/CompaniesPage.jsx";
import CompanyDetailPage from "./pages/CompanyDetailPage.jsx";
import AnomaliesPage from "./pages/AnomaliesPage.jsx";
import AnomalyDetailPage from "./pages/AnomalyDetailPage.jsx";
import DataQualityPage from "./pages/DataQualityPage.jsx";
import InvestigationsPage from "./pages/InvestigationsPage.jsx";
import InvestigationDetailPage from "./pages/InvestigationDetailPage.jsx";
import ResearchPage from "./pages/ResearchPage.jsx";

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
          <Route path="/data-quality" element={<DataQualityPage />} />
          <Route path="/investigations" element={<InvestigationsPage />} />
          <Route path="/investigations/:investigationId" element={<InvestigationDetailPage />} />
          <Route path="/research" element={<ResearchPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
