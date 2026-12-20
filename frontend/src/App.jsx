import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import RoleBasedRoute from './components/auth/RoleBasedRoute';
import { ROLES } from './utils/authHelpers';
import Toast from './components/common/Toast';
import LandingPage from './pages/LandingPage';
import Login from './pages/Login';
import RegisterFamily from './pages/RegisterFamily';
import Dashboard from './pages/Dashboard';
import Households from './pages/Households';
import Alerts from './pages/Alerts';
import VoiceCheckins from './pages/VoiceCheckins';
import NamiLiveConsole from './pages/NamiLiveConsole';
import RiskAssessment from './pages/RiskAssessment';
import AshaWorkers from './pages/AshaWorkers';
import Weather from './pages/Weather';
import Reports from './pages/Reports';
import Settings from './pages/Settings';
import AshaLandingPage from './pages/AshaLandingPage';
import AshaDashboard from './pages/AshaDashboard';
import FamilyDashboard from './pages/FamilyDashboard';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toast />
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register-family" element={<RegisterFamily />} />

          {/* Admin Protected Routes */}
          <Route
            path="/dashboard"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <Dashboard />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/households"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <Households />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/alerts"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <Alerts />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/voice-checkins"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <VoiceCheckins />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/nami-console"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN, ROLES.ASHA_WORKER, ROLES.FAMILY]}>
                <NamiLiveConsole />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/risk-assessment"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <RiskAssessment />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/asha-workers"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <AshaWorkers />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/weather"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <Weather />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/reports"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <Reports />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/settings"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ADMIN]}>
                <Settings />
              </RoleBasedRoute>
            }
          />

          {/* ASHA Worker Protected Routes */}
          <Route
            path="/asha-home"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ASHA_WORKER]}>
                <AshaLandingPage />
              </RoleBasedRoute>
            }
          />
          <Route
            path="/asha-dashboard"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.ASHA_WORKER]}>
                <AshaDashboard />
              </RoleBasedRoute>
            }
          />

          {/* Family Protected Route */}
          <Route
            path="/family-dashboard"
            element={
              <RoleBasedRoute allowedRoles={[ROLES.FAMILY]}>
                <FamilyDashboard />
              </RoleBasedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
