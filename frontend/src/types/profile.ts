export type BusinessStage = 'idea' | 'operating'

export interface ProfileInput {
  business_name: string | null
  sector: string
  idea: string
  district: string | null
  business_stage: BusinessStage
  registered: boolean | null
  capital_lkr: number | null
  loan_request_lkr: number | null
  monthly_revenue_lkr: number | null
  monthly_cost_lkr: number | null
  years_operating: number | null
  documents: string[] | null
}

export interface BusinessProfile extends ProfileInput {
  profile_id: string
}

export const SECTORS = [
  'Agriculture & Agribusiness',
  'Apparel & Textiles',
  'Construction & Engineering',
  'Education & Training',
  'Food & Beverage',
  'Healthcare & Wellness',
  'ICT & Software',
  'Logistics & Transport',
  'Manufacturing',
  'Renewable Energy',
  'Retail & E-Commerce',
  'Tourism & Hospitality',
] as const

export const DISTRICTS = [
  'Colombo',
  'Gampaha',
  'Kalutara',
  'Kandy',
  'Matale',
  'Nuwara Eliya',
  'Galle',
  'Matara',
  'Hambantota',
  'Jaffna',
  'Kurunegala',
  'Anuradhapura',
  'Badulla',
  'Ratnapura',
] as const

export const CANONICAL_DOCUMENTS = [
  { id: 'business_registration', label: 'Business Registration (BR)' },
  { id: 'business_plan', label: 'Business Plan / Pitch Deck' },
  { id: 'supplier_registration', label: 'Supplier Registration' },
] as const

export const COMMON_DOCUMENTS = CANONICAL_DOCUMENTS.map((d) => d.id)

export const EMPTY_PROFILE_INPUT: ProfileInput = {
  business_name: null,
  sector: '',
  idea: '',
  district: null,
  business_stage: 'idea',
  registered: null,
  capital_lkr: null,
  loan_request_lkr: null,
  monthly_revenue_lkr: null,
  monthly_cost_lkr: null,
  years_operating: null,
  documents: null,
}
