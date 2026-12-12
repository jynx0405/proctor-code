import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import AssessmentWorkspacePage from './pages/AssessmentWorkspacePage';
import OnboardingPage from './pages/OnboardingPage';
import ReviewerAuditPage from './pages/ReviewerAuditPage';
import ReviewerRosterPage from './pages/ReviewerRosterPage';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<OnboardingPage />} />
        <Route path="/assessment" element={<AssessmentWorkspacePage />} />
        <Route path="/reviewer" element={<ReviewerRosterPage />} />
        <Route path="/reviewer/sessions/:sessionId" element={<ReviewerAuditPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
