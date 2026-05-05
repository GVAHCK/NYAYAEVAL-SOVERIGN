import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import Layout from './components/Layout';
import DashboardPage from './pages/DashboardPage';
import TenderDetailPage from './pages/TenderDetailPage';
import EvaluationStatusPage from './pages/EvaluationStatusPage';
import ReviewQueuePage from './pages/ReviewQueuePage';
import ReviewDashboardPage from './pages/ReviewDashboardPage';
import EligibilityMatrixPage from './pages/EligibilityMatrixPage';
import AuditTrailPage from './pages/AuditTrailPage';
import NewTenderPage from './pages/NewTenderPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/tenders/new" element={<NewTenderPage />} />
            <Route path="/tenders/:id" element={<TenderDetailPage />} />
            <Route path="/tenders/:id/evaluate" element={<EvaluationStatusPage />} />
            <Route path="/tenders/:id/matrix" element={<EligibilityMatrixPage />} />
            <Route path="/review" element={<ReviewQueuePage />} />
            <Route path="/review/:decisionId" element={<ReviewDashboardPage />} />
            <Route path="/audit/:entityId" element={<AuditTrailPage />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
