import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Layout } from "./components/Layout";
import { LandingPage } from "./pages/LandingPage";
import { ExecutiveOverview } from "./pages/ExecutiveOverview";
import { ConversationExplorer } from "./pages/ConversationExplorer";
import { HumanWorkbench } from "./pages/HumanWorkbench";
import { ScorerCalibration } from "./pages/ScorerCalibration";
import { FailureIntelligence } from "./pages/FailureIntelligence";
import { RegressionRelease } from "./pages/RegressionRelease";
import { MonitoringIntake } from "./pages/MonitoringIntake";
import { EvaluationCopilot } from "./pages/EvaluationCopilot";
import { MethodologyEvidence } from "./pages/MethodologyEvidence";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/overview" element={<Layout><ExecutiveOverview /></Layout>} />
          <Route path="/conversations" element={<Layout><ConversationExplorer /></Layout>} />
          <Route path="/workbench" element={<Layout><HumanWorkbench /></Layout>} />
          <Route path="/calibration" element={<Layout><ScorerCalibration /></Layout>} />
          <Route path="/failures" element={<Layout><FailureIntelligence /></Layout>} />
          <Route path="/regressions" element={<Layout><RegressionRelease /></Layout>} />
          <Route path="/monitoring" element={<Layout><MonitoringIntake /></Layout>} />
          <Route path="/copilot" element={<Layout><EvaluationCopilot /></Layout>} />
          <Route path="/methodology" element={<Layout><MethodologyEvidence /></Layout>} />
          <Route path="*" element={<Navigate to="/overview" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
