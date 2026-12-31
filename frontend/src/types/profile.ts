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
  'Bakery',
  'Construction & Engineering',
  'Education & Training',
  'Food & Beverage',
  'Grocery',
  'Healthcare & Wellness',
  'ICT & Software',
  'Logistics & Transport',
  'Manufacturing',
  'Renewable Energy',
  'Retail & E-Commerce',
  'Tailoring',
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

export const COMMON_DOCUMENTS = [
  'Business Registration (BR)',
  'Tax Identification Number (TIN)',
  'Bank Statements (6 Months)',
  'Audited Financial Statements',
  'Business Plan',
  'Pitch Deck',
  'NIC / Director Identification',
  'Trade License',
  'Supplier Registration',
] as const

const DOCUMENT_ID_MAP: Record<string, string> = {
  'Business Registration (BR)': 'business_registration',
  'Business Plan': 'business_plan',
  'Supplier Registration': 'supplier_registration',
}

const DOCUMENT_LABEL_MAP: Record<string, string> =
  Object.fromEntries(
    Object.entries(DOCUMENT_ID_MAP).map(
      ([label, id]) => [id, label],
    ),
  )

export function toApiDocuments(
  documents: string[] | null | undefined,
): string[] | null | undefined {
  if (documents == null) return documents

  return documents.map(
    (document) => DOCUMENT_ID_MAP[document] ?? document,
  )
}

export function toProfileDocuments(
  documents: string[] | null | undefined,
): string[] | null {
  if (documents == null) return null

  return documents.map(
    (document) => DOCUMENT_LABEL_MAP[document] ?? document,
  )
}

export function toDisplayProfile(
  profile: BusinessProfile,
): BusinessProfile {
  return {
    ...profile,
    documents: toProfileDocuments(profile.documents),
  }
}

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
