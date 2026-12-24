import type {
  AssessmentResponse,
  OpportunityRankingPreference,
  OpportunityRankingResponse,
} from '@/types/api'
import type { DiscoveryOpportunity, OpportunityState, OpportunityType } from '@/types/opportunity'

export type DiscoverySortKey = 'rank' | 'deadline' | 'amount' | 'title'

/** Do not show cached ranks from another run, snapshot, preference or incomplete response. */
export function getMatchingOpportunityRanking(
  assessment: AssessmentResponse | undefined,
  ranking: OpportunityRankingResponse | undefined,
  preference: OpportunityRankingPreference | null,
): OpportunityRankingResponse | undefined {
  if (!assessment || !ranking ||
      (assessment.state !== 'completed' && assessment.state !== 'partial') ||
      ranking.run_id !== assessment.run_id ||
      ranking.assessment_updated_at !== assessment.updated_at ||
      ranking.state !== assessment.state ||
      ranking.data_mode !== assessment.data_mode ||
      ranking.preferred_type !== preference) {
    return undefined
  }

  const source = new Map(assessment.opportunities.map((item) => [item.opportunity_id, item]))
  const results = new Map(assessment.results.map((item) => [item.opportunity_id, item]))
  if (source.size !== assessment.opportunities.length ||
      results.size !== assessment.results.length ||
      results.size !== source.size) return undefined

  const covered = new Set<string>()
  const ranks = new Set<number>()
  for (const item of ranking.ranked_opportunities) {
    const opportunity = source.get(item.opportunity_id)
    const checked = results.get(item.opportunity_id)
    if (!opportunity || !checked || covered.has(item.opportunity_id) ||
        opportunity.type !== item.opportunity_type ||
        opportunity.state !== item.availability ||
        checked.status !== item.eligibility_status ||
        !Number.isInteger(item.rank) || item.rank < 1 ||
        item.rank > ranking.ranked_opportunities.length || ranks.has(item.rank)) {
      return undefined
    }
    covered.add(item.opportunity_id)
    ranks.add(item.rank)
  }
  for (const item of ranking.excluded_opportunities) {
    if (!source.has(item.opportunity_id) || !results.has(item.opportunity_id) ||
        covered.has(item.opportunity_id)) return undefined
    covered.add(item.opportunity_id)
  }

  return covered.size === source.size ? ranking : undefined
}

/** The assessment supplies the underlying evidence and checks; ranking supplies ordering only. */
export function buildRankedDiscoveryOpportunities(
  assessment: AssessmentResponse | undefined,
  opportunityType: OpportunityType,
  ranking?: OpportunityRankingResponse,
): DiscoveryOpportunity[] {
  if (!assessment) return []
  const rankingById = new Map(ranking?.ranked_opportunities.map((item) => [item.opportunity_id, item]))
  const excludedById = new Map(ranking?.excluded_opportunities.map((item) => [item.opportunity_id, item.reason]))
  const results = new Map(assessment.results.map((item) => [item.opportunity_id, item]))

  return assessment.opportunities.filter((item) => item.type === opportunityType).map((item) => {
    const result = results.get(item.opportunity_id)
    const exclusion = excludedById.get(item.opportunity_id)
    return {
      opportunity_id: item.opportunity_id,
      type: item.type,
      title: item.title,
      provider: item.provider,
      // Current ranking availability can supersede a historical availability snapshot.
      // Keep the actual saved eligibility classification separate and unchanged.
      state: exclusion ? 'closed' : item.state,
      deadline_at: item.deadline_at,
      amount_lkr: null,
      match_reason: result?.checks[0]?.reason ?? 'No rule checks returned for this opportunity.',
      eligibility_status: result?.status ?? 'insufficient_information',
      is_demo: item.is_demo,
      evidence: item.evidence,
      requirements: item.rules.map((rule) => rule.field),
      ranking: rankingById.get(item.opportunity_id),
      ranking_exclusion: exclusion,
    }
  })
}

const stateRank: Record<OpportunityState, number> = { active: 0, unknown: 1, closed: 2 }

function deadlineTime(value: string | null): number {
  const time = value ? Date.parse(value) : NaN
  return Number.isFinite(time) ? time : Number.MAX_SAFE_INTEGER
}

/** Backend rank has priority over status/date ordering when rank sort is selected. */
export function sortDiscoveryOpportunities(
  opportunities: DiscoveryOpportunity[],
  sortBy: DiscoverySortKey,
): DiscoveryOpportunity[] {
  return [...opportunities].sort((a, b) => {
    if (sortBy === 'rank') {
      const rankA = a.ranking?.rank ?? Number.POSITIVE_INFINITY
      const rankB = b.ranking?.rank ?? Number.POSITIVE_INFINITY
      if (rankA !== rankB) return rankA - rankB
    }

    // Preserve the legacy availability-first ordering for the other sort modes
    // and for entries without a rank.
    const availability = stateRank[a.state] - stateRank[b.state]
    if (availability !== 0) return availability
    if (sortBy === 'title') return a.title.localeCompare(b.title)
    if (sortBy === 'amount') return (b.amount_lkr ?? -1) - (a.amount_lkr ?? -1)
    return deadlineTime(a.deadline_at) - deadlineTime(b.deadline_at)
  })
}
