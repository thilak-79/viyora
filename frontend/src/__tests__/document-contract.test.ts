import { describe, expect, it } from 'vitest'

import {
  toApiDocuments,
  toProfileDocuments,
} from '@/types/profile'

describe('Document API contract', () => {
  it('converts business plan to its canonical identifier', () => {
    expect(
      toApiDocuments(['Business Plan']),
    ).toEqual(['business_plan'])
  })

  it('converts registration document labels', () => {
    expect(
      toApiDocuments([
        'Business Registration (BR)',
        'Supplier Registration',
      ]),
    ).toEqual([
      'business_registration',
      'supplier_registration',
    ])
  })

  it('converts API identifiers back to display labels', () => {
    expect(
      toProfileDocuments([
        'business_plan',
        'supplier_registration',
      ]),
    ).toEqual([
      'Business Plan',
      'Supplier Registration',
    ])
  })

  it('preserves unknown document information', () => {
    expect(toApiDocuments(null)).toBeNull()
    expect(toApiDocuments(undefined)).toBeUndefined()
  })

  it('preserves an empty document list', () => {
    expect(toApiDocuments([])).toEqual([])
  })

  it('preserves other document names', () => {
    expect(toApiDocuments(['Trade License'])).toEqual([
      'Trade License',
    ])
  })

  it('does not treat a pitch deck as a business plan', () => {
    expect(toApiDocuments(['Pitch Deck'])).not.toContain(
      'business_plan',
    )
  })

  it('handles missing documents in API responses', () => {
    expect(toProfileDocuments(undefined)).toBeNull()
    expect(toProfileDocuments(null)).toBeNull()
  })
})