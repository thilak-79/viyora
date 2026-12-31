import { lazy, Suspense, useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from '@/components/ProtectedRoute'
import { Skeleton } from '@/components/ui/skeleton'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { ProfileProvider } from '@/context/ProfileContext'
import { AppLayout } from '@/layouts/AppLayout'
import { LoginPage } from '@/pages/LoginPage'

const DashboardPage = lazy(() =>
  import('@/pages/DashboardPage').then((m) => ({ default: m.DashboardPage })),
)
const BusinessProfilePage = lazy(() =>
  import('@/pages/BusinessProfilePage').then((m) => ({ default: m.BusinessProfilePage })),
)
const FinancingDiscoveryPage = lazy(() =>
  import('@/pages/FinancingDiscoveryPage').then((m) => ({ default: m.FinancingDiscoveryPage })),
)
const TenderDiscoveryPage = lazy(() =>
  import('@/pages/TenderDiscoveryPage').then((m) => ({ default: m.TenderDiscoveryPage })),
)
const EligibilityAssessmentPage = lazy(() =>
  import('@/pages/EligibilityAssessmentPage').then((m) => ({
    default: m.EligibilityAssessmentPage,
  })),
)
const FinancialAnalysisPage = lazy(() =>
  import('@/pages/FinancialAnalysisPage').then((m) => ({ default: m.FinancialAnalysisPage })),
)
const CompetitorAnalysisPage = lazy(() =>
  import('@/pages/CompetitorAnalysisPage').then((m) => ({ default: m.CompetitorAnalysisPage })),
)
const BusinessReadinessPage = lazy(() =>
  import('@/pages/BusinessReadinessPage').then((m) => ({ default: m.BusinessReadinessPage })),
)
const RoadmapPage = lazy(() =>
  import('@/pages/RoadmapPage').then((m) => ({ default: m.RoadmapPage })),
)
const ReportsPage = lazy(() =>
  import('@/pages/ReportsPage').then((m) => ({ default: m.ReportsPage })),
)

function PageFallback() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-8 w-56" />
      <Skeleton className="h-48 w-full rounded-xl" />
    </div>
  )
}

function Workspace({ owner }: { owner?: string }) {
  const [client] = useState(() => new QueryClient({
    defaultOptions: { queries: { refetchOnWindowFocus: false } },
  }))
  return (
    <QueryClientProvider client={client}>
      <ProfileProvider owner={owner}>
        <AppLayout />
      </ProfileProvider>
    </QueryClientProvider>
  )
}

function AccountWorkspace() {
  const { user } = useAuth()
  return <Workspace key={user?.id ?? 'local'} owner={user?.id} />
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<PageFallback />}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<AccountWorkspace />}>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/business-profile" element={<BusinessProfilePage />} />
                <Route path="/financing-discovery" element={<FinancingDiscoveryPage />} />
                <Route path="/tender-discovery" element={<TenderDiscoveryPage />} />
                <Route path="/eligibility-assessment" element={<EligibilityAssessmentPage />} />
                <Route path="/financial-analysis" element={<FinancialAnalysisPage />} />
                <Route path="/competitor-analysis" element={<CompetitorAnalysisPage />} />
                <Route path="/business-readiness" element={<BusinessReadinessPage />} />
                <Route path="/roadmap" element={<RoadmapPage />} />
                <Route path="/reports" element={<ReportsPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  )
}

export default App
