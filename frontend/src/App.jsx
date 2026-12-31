import React from 'react';
import { Link, Route, Routes } from 'react-router-dom';

import PublicLayout from './layouts/PublicLayout';
import AuthLayout from './layouts/AuthLayout';
import WorkspaceLayout from './layouts/WorkspaceLayout';
import AdminLayout from './layouts/AdminLayout';

import { AdminRoute, ProtectedRoute } from './components/auth/RouteGuards';
import { useAuth } from './context/AuthContext';

import LandingPage from './pages/public/LandingPage';
import DiseaseLibraryPage from './pages/public/DiseaseLibraryPage';
import DiseaseDetailPage from './pages/public/DiseaseDetailPage';
import AboutPage from './pages/public/AboutPage';

import LoginPage from './pages/auth/LoginPage';
import RegisterPage from './pages/auth/RegisterPage';
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage';
import ResetPasswordPage from './pages/auth/ResetPasswordPage';
import VerifyEmailPage from './pages/auth/VerifyEmailPage';

import DashboardHome from './pages/dashboard/DashboardHome';
import DetectPage from './pages/dashboard/DetectPage';
import DetectionResultPage from './pages/dashboard/DetectionResultPage';
import HistoryPage from './pages/dashboard/HistoryPage';
import PredictionDetailPage from './pages/dashboard/PredictionDetailPage';
import AnalyticsPage from './pages/dashboard/AnalyticsPage';
import SettingsPage from './pages/dashboard/SettingsPage';

import AdminOverviewPage from './pages/admin/AdminOverviewPage';
import AdminUsersPage from './pages/admin/AdminUsersPage';
import AdminDiseasesPage from './pages/admin/AdminDiseasesPage';
import AdminActivityPage from './pages/admin/AdminActivityPage';

import { EmptyState } from './components/ui/States';

function NotFoundPage() {
  return (
    <div className="ls-container" style={{ paddingTop: 56, paddingBottom: 56 }}>
      <EmptyState
        title="Page not found"
        description="The requested route does not exist in LEAFSIGHT."
        action={
          <Link to="/" className="ls-btn ls-btn--primary ls-btn--sm">
            Return Home
          </Link>
        }
      />
    </div>
  );
}

export default function App() {
  const { user } = useAuth();
  const sessionKey = user?.id || 'anon';

  return (
    <Routes>
      {/* Public Experience */}
      <Route element={<PublicLayout />}>
        <Route path="/" element={<LandingPage />} />
        <Route path="/diseases" element={<DiseaseLibraryPage />} />
        <Route path="/diseases/:disease" element={<DiseaseDetailPage />} />
        <Route path="/about" element={<AboutPage />} />
      </Route>

      {/* Authentication Interface */}
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
      </Route>

      {/* Authenticated User Workspace — keyed by session user ID so React discards all local state on account switch */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <WorkspaceLayout key={`ws-${sessionKey}`} />
          </ProtectedRoute>
        }
      >
        <Route index element={<DashboardHome />} />
        <Route path="detect" element={<DetectPage />} />
        <Route path="detect/result" element={<DetectionResultPage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="history/:id" element={<PredictionDetailPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="profile" element={<SettingsPage />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>

      {/* Administrator Console (requires active admin role) */}
      <Route
        path="/admin"
        element={
          <AdminRoute>
            <AdminLayout key={`admin-${sessionKey}`} />
          </AdminRoute>
        }
      >
        <Route index element={<AdminOverviewPage />} />
        <Route path="users" element={<AdminUsersPage />} />
        <Route path="diseases" element={<AdminDiseasesPage />} />
        <Route path="activity" element={<AdminActivityPage />} />
      </Route>

      {/* Fallback */}
      <Route element={<PublicLayout />}>
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
