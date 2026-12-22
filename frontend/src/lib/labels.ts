import type { EligibilityStatus, OpportunityState } from '@/types/opportunity'

export function formatEligibilityStatus(status: EligibilityStatus | string): string {
  switch (status) {
    case 'potentially_eligible':
      return 'Potentially Eligible'
    case 'potentially_ineligible':
      return 'Potentially Ineligible'
    case 'insufficient_information':
      return 'Needs More Info'
    case 'closed':
      return 'Closed'
    default:
      return status.replace(/_/g, ' ')
  }
}

export function formatOpportunityState(state: OpportunityState): string {
  switch (state) {
    case 'active':
      return 'Active'
    case 'closed':
      return 'Closed'
    case 'unknown':
      return 'Status Unconfirmed'
  }
}
