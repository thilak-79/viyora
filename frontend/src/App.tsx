import { lazy, Suspense } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from '@/components/ProtectedRoute'
import { Skeleton } from '@/components/ui/skeleton'
import { AuthProvider } from '@/context/AuthContext'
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

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
    },
  },
})

function PageFallback() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-8 w-56" />
      <Skeleton className="h-48 w-full rounded-xl" />
    </div>
  )
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ProfileProvider>
          <BrowserRouter>
            <Suspense fallback={<PageFallback />}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route element={<ProtectedRoute />}>
                  <Route element={<AppLayout />}>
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
        </ProfileProvider>
      </AuthProvider>
    </QueryClientProvider>
  )
}

export default App
