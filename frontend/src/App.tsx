import { lazy, Suspense, useEffect, useState } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Skeleton } from '@/components/ui/skeleton'
import { ProfileProvider } from '@/context/ProfileContext'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { LoginPage } from '@/pages/LoginPage'
import { AppLayout } from '@/layouts/AppLayout'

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

function Workspace({ userId }: { userId?: string }) {
  // A newly mounted workspace owns its own cache, including pending mutations.
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: {
      queries: {
        refetchOnWindowFocus: false,
      },
    },
  }))
  useEffect(() => () => queryClient.clear(), [queryClient])

  return (
    <QueryClientProvider client={queryClient}>
      <ProfileProvider userId={userId}>
        <BrowserRouter>
          <Suspense fallback={<PageFallback />}>
            <Routes>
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
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </ProfileProvider>
    </QueryClientProvider>
  )
}

function AuthGate() {
  const { mode, ready, session, error } = useAuth()

  if (error) {
    return <main role="alert" className="p-8 text-sm text-destructive">{error}</main>
  }
  if (!ready) {
    return <main className="p-8 text-sm text-muted-foreground" role="status">Checking your session...</main>
  }
  if (mode === 'supabase') {
    if (!session) return <LoginPage />
    return <Workspace key={`supabase:${session.user.id}`} userId={session.user.id} />
  }
  // The original session-based development mode keeps its existing storage keys.
  if (mode === 'session') return <Workspace key="local-session" />
  return <main role="alert" className="p-8 text-sm text-destructive">Authentication configuration is invalid.</main>
}

function App() {
  return (
    <AuthProvider>
      <AuthGate />
    </AuthProvider>
  )
}

export default App
