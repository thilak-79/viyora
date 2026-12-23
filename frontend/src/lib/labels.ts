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

export function formatDocumentLabel(docId: string): string {
  switch (docId) {
    case 'business_registration':
      return 'Business Registration (BR)'
    case 'business_plan':
      return 'Business Plan / Pitch Deck'
    case 'supplier_registration':
      return 'Supplier Registration'
    default:
      return docId
  }
}
