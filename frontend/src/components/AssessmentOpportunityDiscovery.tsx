import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { OpportunityDiscoveryView } from '@/components/OpportunityDiscoveryView'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery, useOpportunityRankingQuery } from '@/hooks/useAssessment'
import { buildRankedDiscoveryOpportunities, getMatchingOpportunityRanking } from '@/lib/opportunity-ranking'
import type { OpportunityRankingPreference } from '@/types/api'
import type { DiscoveryOpportunity, OpportunityType } from '@/types/opportunity'

interface Props {
  title: string
  description: string
  opportunityType: OpportunityType
  mockOpportunities: DiscoveryOpportunity[]
  emptyDescription: string
}

export function AssessmentOpportunityDiscovery({
  title,
  description,
  opportunityType,
  mockOpportunities,
  emptyDescription,
}: Props) {
  const { runId, dataSourceMode } = useProfile()
  const isApi = dataSourceMode === 'api'
  const [preference, setPreference] = useState<OpportunityRankingPreference | null>(null)
  const assessment = useAssessmentQuery(isApi ? runId : null)
  const saved = assessment.data?.run_id === runId ? assessment.data : undefined
  const ready = saved?.state === 'completed' || saved?.state === 'partial'
  const rankingRunId = isApi && ready && !assessment.isError ? runId : null
  const rankingQuery = useOpportunityRankingQuery(
    rankingRunId,
    rankingRunId ? saved?.updated_at ?? null : null,
    preference,
  )

  // A refetch or error must not make an older ranking appear current.
  const ranking = rankingRunId && !rankingQuery.isError &&
    !rankingQuery.isFetching && !assessment.isFetching
    ? getMatchingOpportunityRanking(saved, rankingQuery.data, preference)
    : undefined

  if (!isApi) {
    return (
      <OpportunityDiscoveryView
        key="mock"
        title={title}
        description={description}
        opportunities={mockOpportunities}
      />
    )
  }
  if (!runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment yet</p>
          <p className="text-xs text-muted-foreground">{emptyDescription}</p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  const refresh = () => {
    void assessment.refetch()
    if (rankingRunId) void rankingQuery.refetch()
  }
  const rankingBusy = rankingQuery.isFetching || assessment.isFetching
  const dataLabel = saved?.data_mode === 'demo' ? 'Demo Assessment'
    : saved?.data_mode === 'live' ? 'API Assessment' : 'API Mode'

  const rankingPanel = ready ? (
    <Card>
      <CardContent className="pt-6 space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <h3 className="text-sm font-semibold">Opportunity ranking</h3>
            <p className="text-xs text-muted-foreground">
              Overall rank across both financing and tenders, not an approval probability.
            </p>
          </div>
          <div className="space-y-1 w-full sm:w-56">
            <Label htmlFor="ranking-preference">Ranking preference</Label>
            <Select value={preference ?? 'any'} onValueChange={(value) => {
              setPreference(value === 'loan' || value === 'tender' ? value : null)
            }}>
              <SelectTrigger id="ranking-preference" className="w-full">
                <SelectValue>
                  {preference === 'loan'
                    ? 'Prefer financing'
                    : preference === 'tender'
                      ? 'Prefer tenders'
                      : 'No preference'}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="any">No preference</SelectItem>
                <SelectItem value="loan">Prefer financing</SelectItem>
                <SelectItem value="tender">Prefer tenders</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
        {assessment.isError ? (
          <p className="text-sm text-destructive" role="alert">Assessment refresh failed. Showing saved items without a current ranking.</p>
        ) : rankingBusy ? (
          <p className="text-sm text-muted-foreground" role="status">Loading current backend ranking...</p>
        ) : rankingQuery.isError ? (
          <p className="text-sm text-destructive" role="alert">
            {rankingQuery.error instanceof Error ? rankingQuery.error.message : 'Ranking is unavailable.'}
            {' '}Showing saved opportunities without ranks. Use Refresh to retry.
          </p>
        ) : ranking ? (
          <>
            <p className="text-xs text-muted-foreground" role="status">
              {ranking.ranked_opportunities.length} ranked overall · {ranking.excluded_opportunities.length} closed or expired · As of {new Date(ranking.as_of).toLocaleString()}
            </p>
            {ranking.warnings.length > 0 && (
              <ul className="list-disc pl-5 text-xs text-muted-foreground space-y-1">
                {ranking.warnings.map((warning) => <li key={warning}>{warning}</li>)}
              </ul>
            )}
            <p className="text-xs text-muted-foreground">{ranking.disclaimer}</p>
          </>
        ) : (
          <p className="text-sm text-muted-foreground" role="status">
            No ranking matching this assessment snapshot is available. Refresh to retry.
          </p>
        )}
      </CardContent>
    </Card>
  ) : null

  return (
    <div className="space-y-4">
      <AssessmentStateNotice
        runId={runId}
        isLoading={assessment.isLoading}
        isError={assessment.isError}
        error={assessment.error}
        data={saved}
        onRetry={refresh}
      />

      <OpportunityDiscoveryView
        key={`api-${runId}`}
        title={title}
        description={description}
        opportunities={buildRankedDiscoveryOpportunities(saved, opportunityType, ranking)}
        dataLabel={dataLabel}
        enableRanking
        onRefresh={refresh}
        isRefreshing={rankingBusy}
        isLoading={assessment.isLoading}
        rankingPanel={rankingPanel}
      />
    </div>
  )
}
