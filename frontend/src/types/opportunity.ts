import type { ExcludedOpportunity, RankedOpportunity } from '@/types/api'

export type OpportunityType = 'loan' | 'tender'
export type OpportunityState = 'active' | 'closed' | 'unknown'
export type EligibilityStatus =
  | 'potentially_eligible'
  | 'potentially_ineligible'
  | 'insufficient_information'
  | 'closed'

export interface EvidenceItem {
  evidence_id: string
  source_id: string
  source_url: string
  quote: string
  retrieved_at: string
  section?: string | null
}

export interface DiscoveryOpportunity {
  opportunity_id: string
  type: OpportunityType
  title: string
  provider: string
  state: OpportunityState
  deadline_at: string | null
  amount_lkr: number | null
  match_reason: string
  eligibility_status: EligibilityStatus
  is_demo: boolean
  evidence: EvidenceItem[]
  requirements: string[]
  ranking?: RankedOpportunity
  ranking_exclusion?: ExcludedOpportunity['reason']
}

export const MOCK_FINANCING_OPPORTUNITIES: DiscoveryOpportunity[] = [
  {
    opportunity_id: 'opp-sme-green-01',
    type: 'loan',
    title: 'SME Green Growth Credit Line',
    provider: 'National Development Bank',
    state: 'active',
    deadline_at: '2027-03-31T00:00:00Z',
    amount_lkr: 15_000_000,
    match_reason: 'Matches operating SMEs seeking working capital or equipment upgrades.',
    eligibility_status: 'potentially_eligible',
    is_demo: true,
    requirements: ['Registered business', 'Minimum 1 year operating', '6-month bank statements'],
    evidence: [
      {
        evidence_id: 'ev-fin-01',
        source_id: 'ndb-sme-portal',
        source_url: 'https://example.org/ndb-green-credit',
        quote: 'Concessionary credit up to LKR 15M for registered SMEs.',
        retrieved_at: '2026-12-20T09:00:00Z',
        section: 'Eligibility & Limits',
      },
    ],
  },
  {
    opportunity_id: 'opp-export-dev-02',
    type: 'loan',
    title: 'Export Working Capital Facility',
    provider: 'Commercial Bank SME Desk',
    state: 'active',
    deadline_at: null,
    amount_lkr: 10_000_000,
    match_reason: 'Aligned with export-oriented businesses; additional financial data needed.',
    eligibility_status: 'insufficient_information',
    is_demo: true,
    requirements: ['Export registration or purchase order', 'Audited financial statements'],
    evidence: [
      {
        evidence_id: 'ev-fin-02',
        source_id: 'combank-export',
        source_url: 'https://example.org/combank-export-facility',
        quote: 'Rolling working capital facility for export-focused enterprises.',
        retrieved_at: '2026-12-19T14:30:00Z',
        section: 'Program Overview',
      },
    ],
  },
  {
    opportunity_id: 'opp-micro-seed-03',
    type: 'loan',
    title: 'Early-Stage Innovation Grant',
    provider: 'Ministry of Industries',
    state: 'closed',
    deadline_at: '2026-11-15T00:00:00Z',
    amount_lkr: 2_500_000,
    match_reason: 'Targeted at idea-stage ventures; application window has closed.',
    eligibility_status: 'closed',
    is_demo: true,
    requirements: ['Pitch deck', 'NIC / Director IDs'],
    evidence: [
      {
        evidence_id: 'ev-fin-03',
        source_id: 'moi-grants',
        source_url: 'https://example.org/moi-innovation-grant',
        quote: '2026 cohort applications closed on November 15, 2026.',
        retrieved_at: '2026-12-01T08:00:00Z',
        section: 'Timeline',
      },
    ],
  },
  {
    opportunity_id: 'opp-agro-tech-04',
    type: 'loan',
    title: 'Agri-Value Chain Modernization Fund',
    provider: 'Regional Development Bank',
    state: 'unknown',
    deadline_at: null,
    amount_lkr: null,
    match_reason: 'Potential sector fit; current intake status unconfirmed.',
    eligibility_status: 'insufficient_information',
    is_demo: true,
    requirements: ['Business Registration (BR)', 'Project proposal'],
    evidence: [
      {
        evidence_id: 'ev-fin-04',
        source_id: 'rdb-agro',
        source_url: 'https://example.org/rdb-agri-fund',
        quote: 'Funding terms and intake dates subject to quarterly circular.',
        retrieved_at: '2026-12-18T11:15:00Z',
        section: 'Notice',
      },
    ],
  },
]

export const MOCK_TENDER_OPPORTUNITIES: DiscoveryOpportunity[] = [
  {
    opportunity_id: 'tnd-agri-2026-04',
    type: 'tender',
    title: 'Regional Supply & Packaging Contract',
    provider: 'Ministry of Agriculture',
    state: 'active',
    deadline_at: '2027-01-18T15:00:00Z',
    amount_lkr: 8_500_000,
    match_reason: 'Matches agriculture & packaging capabilities.',
    eligibility_status: 'potentially_eligible',
    is_demo: true,
    requirements: ['Business Registration (BR)', 'Tax Identification Number (TIN)', 'Bid bond'],
    evidence: [
      {
        evidence_id: 'ev-tnd-01',
        source_id: 'moa-procurement',
        source_url: 'https://example.org/tenders/moa-2026-04',
        quote: 'Sealed bids invited for regional agricultural packaging supply.',
        retrieved_at: '2026-12-21T10:00:00Z',
        section: 'Invitation for Bids',
      },
    ],
  },
  {
    opportunity_id: 'tnd-ict-2026-11',
    type: 'tender',
    title: 'Municipal Digital Portal Modernization',
    provider: 'Western Provincial Council',
    state: 'active',
    deadline_at: '2027-02-02T14:00:00Z',
    amount_lkr: 12_000_000,
    match_reason: 'Requires 3+ years operating history and audited accounts.',
    eligibility_status: 'potentially_ineligible',
    is_demo: true,
    requirements: ['3+ years operating', 'Audited Financial Statements', 'ICTAC registration'],
    evidence: [
      {
        evidence_id: 'ev-tnd-02',
        source_id: 'wpc-procurement',
        source_url: 'https://example.org/tenders/wpc-2026-11',
        quote: 'Bidders must demonstrate 3 years of continuous software delivery.',
        retrieved_at: '2026-12-20T16:00:00Z',
        section: 'Qualification Criteria',
      },
    ],
  },
  {
    opportunity_id: 'tnd-log-2026-09',
    type: 'tender',
    title: 'Cold-Chain Distribution Services',
    provider: 'State Trading Corporation',
    state: 'closed',
    deadline_at: '2026-12-05T12:00:00Z',
    amount_lkr: 6_200_000,
    match_reason: 'Submission deadline has passed.',
    eligibility_status: 'closed',
    is_demo: true,
    requirements: ['Fleet registration', 'Trade License'],
    evidence: [
      {
        evidence_id: 'ev-tnd-03',
        source_id: 'stc-tenders',
        source_url: 'https://example.org/tenders/stc-2026-09',
        quote: 'Bid closing date: December 5, 2026 at 12:00 PM.',
        retrieved_at: '2026-12-06T09:00:00Z',
        section: 'Closing Notice',
      },
    ],
  },
  {
    opportunity_id: 'tnd-ene-2026-15',
    type: 'tender',
    title: 'Solar Rooftop Maintenance Framework',
    provider: 'Ceylon Electricity Board',
    state: 'unknown',
    deadline_at: null,
    amount_lkr: null,
    match_reason: 'Tender notice published; official closing date pending addendum.',
    eligibility_status: 'insufficient_information',
    is_demo: true,
    requirements: ['Electrical contractor license', 'TIN certificate'],
    evidence: [
      {
        evidence_id: 'ev-tnd-04',
        source_id: 'ceb-tenders',
        source_url: 'https://example.org/tenders/ceb-2026-15',
        quote: 'Addendum with revised submission schedule to be announced.',
        retrieved_at: '2026-12-19T12:00:00Z',
        section: 'Addendum Notice',
      },
    ],
  },
]
