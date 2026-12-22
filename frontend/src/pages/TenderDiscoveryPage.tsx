import { Link } from 'react-router-dom'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { OpportunityDiscoveryView } from '@/components/OpportunityDiscoveryView'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery } from '@/hooks/useAssessment'
import { MOCK_TENDER_OPPORTUNITIES, type DiscoveryOpportunity } from '@/types/opportunity'

export function TenderDiscoveryPage() {
  const { runId, dataSourceMode } = useProfile()
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)

  if (dataSourceMode === 'mock') {
    return (
      <OpportunityDiscoveryView
        title="Tender Discovery"
        description="Track public and private procurement tenders aligned with your capabilities."
        opportunities={MOCK_TENDER_OPPORTUNITIES}
      />
    )
  }

  if (!runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment yet</p>
          <p className="text-xs text-muted-foreground">
            Save your Business Profile to run an assessment and discover matching tenders.
          </p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  const liveOpportunities: DiscoveryOpportunity[] = (assessment.data?.opportunities ?? [])
    .filter((o) => o.type === 'tender')
    .map((o) => {
      const res = assessment.data?.results.find((r) => r.opportunity_id === o.opportunity_id)
      return {
        opportunity_id: o.opportunity_id,
        type: o.type,
        title: o.title,
        provider: o.provider,
        state: o.state,
        deadline_at: o.deadline_at,
        amount_lkr: null,
        match_reason: res?.checks[0]?.reason ?? 'Evaluated against your business profile.',
        eligibility_status: res?.status ?? 'insufficient_information',
        is_demo: o.is_demo,
        evidence: o.evidence,
        requirements: o.rules.map((r) => r.field),
      }
    })

  return (
    <div className="space-y-4">
      <AssessmentStateNotice
        runId={runId}
        isLoading={assessment.isLoading}
        isError={assessment.isError}
        error={assessment.error}
        data={assessment.data}
        onRetry={() => assessment.refetch()}
      />
      <OpportunityDiscoveryView
        title="Tender Discovery"
        description="Track public and private procurement tenders aligned with your capabilities."
        opportunities={liveOpportunities}
      />
    </div>
  )
}
