import { assert, describe, it } from 'vitest'
import type { AssessmentResponse, OpportunityRankingResponse, RankedOpportunity } from '../types/api'
import type { DiscoveryOpportunity } from '../types/opportunity'
import {
  buildRankedDiscoveryOpportunities,
  getMatchingOpportunityRanking,
  sortDiscoveryOpportunities,
} from '../lib/opportunity-ranking'

const refreshedAt = '2026-12-23T14:12:58.274990Z'
const loanRule = {
  rule_id: 'demo_loan_r1',
  field: 'registered',
  operator: 'eq' as const,
  expected: true,
  mandatory: true,
  evidence_ids: ['demo_loan_ev1'],
}
const evidence = {
  evidence_id: 'demo_loan_ev1',
  source_id: 'demo_loan_source',
  source_url: 'https://example.invalid/demo_loan',
  page: 1,
  quote: 'SYNTHETIC FIXTURE',
  retrieved_at: refreshedAt,
  section: null,
}
const assessment: AssessmentResponse = {
  run_id: 'test-run',
  profile_id: 'test-profile',
  state: 'completed',
  data_mode: 'demo',
  results: [
    {
      opportunity_id: 'demo_loan',
      status: 'potentially_ineligible',
      checks: [{
        rule_id: 'demo_loan_r1',
        status: 'fail',
        reason: 'Synthetic check: registered is fail.',
        evidence_ids: ['demo_loan_ev1'],
        actual: false,
        expected: true,
      }],
      missing_documents: ['business_registration'],
      warnings: [],
    },
    {
      opportunity_id: 'demo_tender',
      status: 'potentially_ineligible',
      checks: [],
      missing_documents: ['supplier_registration'],
      warnings: [],
    },
  ],
  opportunities: [
    {
      opportunity_id: 'demo_loan', type: 'loan', title: 'DEMO: fictional SME loan',
      provider: 'Fictional Demo Provider', state: 'unknown', deadline_at: null,
      rules: [loanRule], evidence: [evidence], is_demo: true,
    },
    {
      opportunity_id: 'demo_tender', type: 'tender', title: 'DEMO: fictional supplier tender',
      provider: 'Fictional Demo Provider', state: 'unknown', deadline_at: null,
      rules: [], evidence: [], is_demo: true,
    },
  ],
  financial_scenarios: [],
  readiness: [],
  competitors: [],
  warnings: [],
  trace: [],
  planner: null,
  created_at: refreshedAt,
  updated_at: refreshedAt,
  disclaimer: 'Illustrative only',
}
const loanRank: RankedOpportunity = {
  rank: 1, opportunity_id: 'demo_loan', title: 'DEMO: fictional SME loan',
  opportunity_type: 'loan', eligibility_status: 'potentially_ineligible',
  availability: 'unknown', mandatory_passed: 1, mandatory_total: 2,
  preferred_type_match: null, missing_documents: ['business_registration'],
  reasons: ['1 of 2 mandatory requirements satisfied.'],
}
const tenderRank: RankedOpportunity = {
  rank: 2, opportunity_id: 'demo_tender', title: 'DEMO: fictional supplier tender',
  opportunity_type: 'tender', eligibility_status: 'potentially_ineligible',
  availability: 'unknown', mandatory_passed: 0, mandatory_total: 2,
  preferred_type_match: null, missing_documents: ['supplier_registration'],
  reasons: ['0 of 2 mandatory requirements satisfied.'],
}
const ranking: OpportunityRankingResponse = {
  run_id: assessment.run_id,
  state: 'completed',
  data_mode: 'demo',
  assessment_updated_at: refreshedAt,
  as_of: '2026-12-23T14:13:30.062969Z',
  preferred_type: null,
  ranked_opportunities: [loanRank, tenderRank],
  excluded_opportunities: [],
  warnings: [],
  disclaimer: 'Relative ordering, not approval.',
}

describe('Opportunity ranking integration', () => {
  it('accepts the matching backend snapshot', () => {
    assert.strictEqual(getMatchingOpportunityRanking(assessment, ranking, null), ranking)
  })

  it('rejects a ranking from another run or assessment revision', () => {
    assert.strictEqual(getMatchingOpportunityRanking(assessment, { ...ranking, run_id: 'old-run' }, null), undefined)
    assert.strictEqual(getMatchingOpportunityRanking(assessment, {
      ...ranking, assessment_updated_at: '2026-12-23T00:00:00Z',
    }, null), undefined)
  })

  it('rejects stale preference and unfinished assessment ranking', () => {
    assert.strictEqual(getMatchingOpportunityRanking(assessment, ranking, 'tender'), undefined)
    assert.strictEqual(getMatchingOpportunityRanking({ ...assessment, state: 'running' }, ranking, null), undefined)
    assert.strictEqual(getMatchingOpportunityRanking({ ...assessment, data_mode: 'live' }, ranking, null), undefined)
  })

  it('rejects partial coverage, duplicate IDs or duplicate ranks', () => {
    for (const items of [[loanRank], [loanRank, loanRank], [loanRank, { ...tenderRank, rank: 1 }]]) {
      assert.strictEqual(getMatchingOpportunityRanking(assessment, {
        ...ranking, ranked_opportunities: items,
      }, null), undefined)
    }
  })

  it('rejects an inconsistent ranked status or opportunity type', () => {
    assert.strictEqual(getMatchingOpportunityRanking(assessment, {
      ...ranking, ranked_opportunities: [
        { ...loanRank, eligibility_status: 'potentially_eligible' }, tenderRank,
      ],
    }, null), undefined)
    assert.strictEqual(getMatchingOpportunityRanking(assessment, {
      ...ranking, ranked_opportunities: [
        { ...loanRank, opportunity_type: 'tender' }, tenderRank,
      ],
    }, null), undefined)
  })

  it('keeps global ranks unchanged when filtering to one opportunity type', () => {
    const loans = buildRankedDiscoveryOpportunities(assessment, 'loan', ranking)
    const tenders = buildRankedDiscoveryOpportunities(assessment, 'tender', ranking)
    assert.strictEqual(loans.length, 1)
    assert.strictEqual(loans[0]?.ranking?.rank, 1)
    assert.strictEqual(tenders[0]?.ranking?.rank, 2)
    assert.deepEqual(loans[0]?.evidence, [evidence])
    assert.deepEqual(loans[0]?.requirements, ['registered'])
    assert.strictEqual(loans[0]?.eligibility_status, 'potentially_ineligible')
  })

  it('retains saved results without inventing a rank when ranking is unavailable', () => {
    const loans = buildRankedDiscoveryOpportunities(assessment, 'loan')
    assert.strictEqual(loans.length, 1)
    assert.strictEqual(loans[0]?.ranking, undefined)
    assert.strictEqual(loans[0]?.eligibility_status, 'potentially_ineligible')
  })

  it('retains excluded entries as closed and unranked while preserving saved eligibility', () => {
    const excluded: OpportunityRankingResponse = {
      ...ranking,
      ranked_opportunities: [loanRank],
      excluded_opportunities: [{ opportunity_id: 'demo_tender', reason: 'expired' }],
    }
    assert.strictEqual(getMatchingOpportunityRanking(assessment, excluded, null), excluded)
    const item = buildRankedDiscoveryOpportunities(assessment, 'tender', excluded)[0]
    assert.strictEqual(item?.ranking, undefined)
    assert.strictEqual(item?.ranking_exclusion, 'expired')
    assert.strictEqual(item?.state, 'closed')
    assert.strictEqual(item?.eligibility_status, 'potentially_ineligible')
  })

  it('sorts by backend rank before availability when rank is selected', () => {
    const loan = buildRankedDiscoveryOpportunities(assessment, 'loan', ranking)[0]
    const tender = buildRankedDiscoveryOpportunities(assessment, 'tender', ranking)[0]
    if (!loan || !tender) throw new Error('Expected two discovery items')
    const activeTender: DiscoveryOpportunity = { ...tender, state: 'active' }
    const unranked: DiscoveryOpportunity = {
      ...activeTender, opportunity_id: 'unranked', ranking: undefined,
    }
    const list = [activeTender, unranked, loan]
    assert.deepEqual(sortDiscoveryOpportunities(list, 'rank').map((item) => item.opportunity_id),
      ['demo_loan', 'demo_tender', 'unranked'])
    assert.deepEqual(list.map((item) => item.opportunity_id), ['demo_tender', 'unranked', 'demo_loan'])
  })

  it('preserves legacy availability-first sort for deadline and explicit alternate sorts', () => {
    const loan = buildRankedDiscoveryOpportunities(assessment, 'loan', ranking)[0]
    const tender = buildRankedDiscoveryOpportunities(assessment, 'tender', ranking)[0]
    if (!loan || !tender) throw new Error('Expected two discovery items')
    const list: DiscoveryOpportunity[] = [
      { ...loan, title: 'Z loan', state: 'active', amount_lkr: 100, deadline_at: '2027-02-01T00:00:00Z' },
      { ...loan, opportunity_id: 'closed', state: 'closed', amount_lkr: 1000 },
      { ...tender, title: 'A tender', state: 'active', amount_lkr: 200, deadline_at: '2027-01-01T00:00:00Z' },
    ]
    for (const mode of ['deadline', 'title', 'amount'] as const) {
      assert.deepEqual(sortDiscoveryOpportunities(list, mode).map((item) => item.opportunity_id),
        ['demo_tender', 'demo_loan', 'closed'])
    }
  })
})
