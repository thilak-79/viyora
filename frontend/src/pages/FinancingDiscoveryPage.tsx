import { AssessmentOpportunityDiscovery } from '@/components/AssessmentOpportunityDiscovery'
import { MOCK_FINANCING_OPPORTUNITIES } from '@/types/opportunity'

export function FinancingDiscoveryPage() {
  return (
    <AssessmentOpportunityDiscovery
      title="Financing Discovery"
      description="Explore tailored grants, credit facilities, and institutional financing programs."
      opportunityType="loan"
      mockOpportunities={MOCK_FINANCING_OPPORTUNITIES}
      emptyDescription="Save your Business Profile to run an assessment and discover matching financing programs."
    />
  )
}
