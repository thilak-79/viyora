import { AssessmentOpportunityDiscovery } from '@/components/AssessmentOpportunityDiscovery'
import { MOCK_TENDER_OPPORTUNITIES } from '@/types/opportunity'

export function TenderDiscoveryPage() {
  return (
    <AssessmentOpportunityDiscovery
      title="Tender Discovery"
      description="Track public and private procurement tenders aligned with your capabilities."
      opportunityType="tender"
      mockOpportunities={MOCK_TENDER_OPPORTUNITIES}
      emptyDescription="Save your Business Profile to run an assessment and discover matching tenders."
    />
  )
}
