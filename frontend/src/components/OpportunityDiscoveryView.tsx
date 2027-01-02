import { useMemo, useState, type ReactNode } from 'react'
import { Calendar, ExternalLink, RefreshCw, Search } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { formatEligibilityStatus, formatOpportunityState } from '@/lib/labels'
import { sortDiscoveryOpportunities, type DiscoverySortKey } from '@/lib/opportunity-ranking'
import type {
  DiscoveryOpportunity,
  EligibilityStatus,
  OpportunityState,
} from '@/types/opportunity'

interface OpportunityDiscoveryViewProps {
  title: string
  description: string
  opportunities: DiscoveryOpportunity[]
  dataLabel?: string
  enableRanking?: boolean
  onRefresh?: () => void
  isRefreshing?: boolean
  isLoading?: boolean
  rankingPanel?: ReactNode
}

function formatDeadline(iso: string | null): string {
  if (!iso) return 'Not available'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return 'Not available'
  return date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

function isExpiredDeadline(iso: string | null): boolean {
  if (!iso) return false
  const ms = new Date(iso).getTime()
  return !Number.isNaN(ms) && ms < Date.now()
}

function getEffectiveState(item: DiscoveryOpportunity): OpportunityState {
  if (item.ranking_exclusion === 'expired' || isExpiredDeadline(item.deadline_at)) {
    return 'closed'
  }
  return item.state
}

function stateBadgeVariant(state: OpportunityState): 'default' | 'secondary' | 'outline' {
  if (state === 'active') return 'default'
  if (state === 'closed') return 'secondary'
  return 'outline'
}

function eligibilityBadgeVariant(
  status: EligibilityStatus,
): 'default' | 'secondary' | 'outline' | 'destructive' {
  if (status === 'potentially_eligible') return 'default'
  if (status === 'potentially_ineligible') return 'destructive'
  if (status === 'insufficient_information') return 'secondary'
  return 'outline'
}

export function OpportunityDiscoveryView({
  title,
  description,
  opportunities,
  dataLabel = 'Mock Data',
  enableRanking = false,
  onRefresh,
  isRefreshing = false,
  isLoading = false,
  rankingPanel,
}: OpportunityDiscoveryViewProps) {
  const [search, setSearch] = useState('')
  const [stateFilter, setStateFilter] = useState<'all' | OpportunityState>('all')
  const [eligibilityFilter, setEligibilityFilter] = useState<'all' | EligibilityStatus>('all')
  const [sortBy, setSortBy] = useState<DiscoverySortKey>(enableRanking ? 'rank' : 'deadline')
  const [loading, setLoading] = useState(false)
  const [selectedId, setSelected] = useState<string | null>(null)
  const selected = opportunities.find((item) => item.opportunity_id === selectedId) ?? null

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    const list = opportunities.filter((item) => {
      const effectiveState = getEffectiveState(item)
      if (stateFilter !== 'all' && effectiveState !== stateFilter) return false
      if (eligibilityFilter !== 'all' && item.eligibility_status !== eligibilityFilter) return false
      if (q) {
        const haystack = `${item.title} ${item.provider} ${item.match_reason}`.toLowerCase()
        if (!haystack.includes(q)) return false
      }
      return true
    })

    return sortDiscoveryOpportunities(list, sortBy)
  }, [opportunities, search, stateFilter, eligibilityFilter, sortBy])

  const simulateRefresh = () => {
    setLoading(true)
    setTimeout(() => setLoading(false), 500)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h2>
            <Badge variant="outline" className="text-xs">
              {dataLabel}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>

        <Button variant="outline" size="sm" onClick={onRefresh ?? simulateRefresh} disabled={isRefreshing || loading}>
          <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
          Refresh
        </Button>
      </div>

      {rankingPanel}

      {/* Filters & Search */}
      <Card>
        <CardContent className="pt-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="relative">
              <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
              <Input
                placeholder="Search title, provider..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>

            <Select
              value={stateFilter}
              onValueChange={(val) => setStateFilter((val ?? 'all') as 'all' | OpportunityState)}
            >
              <SelectTrigger className="w-full">
                <SelectValue>
                  {stateFilter === 'all'
                    ? 'All States'
                    : formatOpportunityState(stateFilter)}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All States</SelectItem>
                <SelectItem value="active">Active</SelectItem>
                <SelectItem value="closed">Closed</SelectItem>
                <SelectItem value="unknown">Unknown</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={eligibilityFilter}
              onValueChange={(val) =>
                setEligibilityFilter((val ?? 'all') as 'all' | EligibilityStatus)
              }
            >
              <SelectTrigger className="w-full">
                <SelectValue>
                  {eligibilityFilter === 'all'
                    ? 'All Eligibility'
                    : formatEligibilityStatus(eligibilityFilter)}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Eligibility</SelectItem>
                <SelectItem value="potentially_eligible">Potentially Eligible</SelectItem>
                <SelectItem value="insufficient_information">Insufficient Info</SelectItem>
                <SelectItem value="potentially_ineligible">Potentially Ineligible</SelectItem>
                <SelectItem value="closed">Closed</SelectItem>
              </SelectContent>
            </Select>

            <Select value={sortBy} onValueChange={(val) => setSortBy((val ?? (enableRanking ? 'rank' : 'deadline')) as DiscoverySortKey)}>
              <SelectTrigger className="w-full">
                <SelectValue>
                  {{
                    rank: 'Backend Rank',
                    deadline: 'Earliest Deadline',
                    amount: 'Highest Amount',
                    title: 'Title (A-Z)',
                  }[sortBy]}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                {enableRanking && <SelectItem value="rank">Sort: Backend Rank</SelectItem>}
                <SelectItem value="deadline">Sort: Earliest Deadline</SelectItem>
                <SelectItem value="amount">Sort: Highest Amount</SelectItem>
                <SelectItem value="title">Sort: Title (A–Z)</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Results */}
      {loading || isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Card key={i}>
              <CardHeader className="space-y-2">
                <Skeleton className="h-5 w-3/4" />
                <Skeleton className="h-4 w-1/2" />
              </CardHeader>
              <CardContent className="space-y-3">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-8 w-32" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center space-y-3">
            <p className="text-sm font-medium text-foreground">No matching opportunities found</p>
            <p className="text-xs text-muted-foreground">
              Try adjusting your search query or clearing active filters.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSearch('')
                setStateFilter('all')
                setEligibilityFilter('all')
              }}
            >
              Reset Filters
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((item) => (
            <Card key={item.opportunity_id} className="flex flex-col justify-between">
              <CardHeader className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="space-y-1">
                    <CardTitle className="text-base leading-snug">{item.title}</CardTitle>
                    <CardDescription>{item.provider}</CardDescription>
                    {item.ranking && (
                      <Badge variant="outline" className="mt-1">Overall rank #{item.ranking.rank}</Badge>
                    )}
                    {item.ranking_exclusion && (
                      <Badge variant="secondary" className="mt-1">Not ranked: {item.ranking_exclusion}</Badge>
                    )}
                  </div>
                  <Badge variant={stateBadgeVariant(getEffectiveState(item))} className="shrink-0">
                    {formatOpportunityState(getEffectiveState(item))}
                  </Badge>
                </div>
              </CardHeader>

              <CardContent className="space-y-4">
                <p className="text-sm text-muted-foreground">{item.match_reason}</p>

                {item.ranking && (
                  <div className="space-y-1 rounded-md border border-border p-3 text-xs">
                    <p>
                      {item.ranking.mandatory_total > 0
                        ? <strong>{item.ranking.mandatory_passed} of {item.ranking.mandatory_total} mandatory checks satisfied</strong>
                        : 'No mandatory requirements supplied'}
                    </p>
                    {item.ranking.missing_documents.length > 0 && (
                      <p className="text-muted-foreground">Missing or unconfirmed: {item.ranking.missing_documents.join(', ')}</p>
                    )}
                    {item.ranking.preferred_type_match !== null && (
                      <p className="text-muted-foreground">{item.ranking.preferred_type_match ? 'Matches selected preference' : 'Outside selected preference'}</p>
                    )}
                  </div>
                )}
                {item.ranking_exclusion && (
                  <p className="rounded-md border border-border p-3 text-xs text-muted-foreground">
                    Excluded from ranking: {item.ranking_exclusion === 'expired' ? 'deadline has passed' : 'opportunity is closed'}.
                    Eligibility shown is from the saved assessment.
                  </p>
                )}

                <div className="grid grid-cols-2 gap-3 text-xs rounded-md border border-border bg-muted/30 p-3">
                  <div>
                    <span className="text-muted-foreground block">Amount</span>
                    <span className="font-semibold text-foreground tabular-nums">
                      {item.amount_lkr !== null
                        ? `LKR ${item.amount_lkr.toLocaleString()}`
                        : 'Not available'}
                    </span>
                  </div>
                  <div>
                    <span className="text-muted-foreground block">Deadline</span>
                    <span className="font-semibold text-foreground inline-flex items-center gap-1">
                      <Calendar className="h-3 w-3 text-muted-foreground" />
                      {formatDeadline(item.deadline_at)}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <Badge variant={eligibilityBadgeVariant(item.eligibility_status)}>
                    {formatEligibilityStatus(item.eligibility_status)}
                  </Badge>

                  <div className="flex items-center gap-2">
                    {item.evidence[0]?.source_url && (
                      <a
                        href={item.evidence[0].source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-medium text-muted-foreground hover:text-foreground inline-flex items-center gap-1"
                      >
                        Source
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                    <Button size="sm" variant="outline" onClick={() => setSelected(item.opportunity_id)}>
                      View Details
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Opportunity Detail Dialog */}
      <Dialog open={selected !== null} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent className="max-w-lg max-h-[85vh] overflow-y-auto">
          {selected && (
            <>
              <DialogHeader>
                <div className="flex items-center gap-2">
                  <Badge variant={stateBadgeVariant(getEffectiveState(selected))}>
                    {formatOpportunityState(getEffectiveState(selected))}
                  </Badge>
                  <Badge variant={eligibilityBadgeVariant(selected.eligibility_status)}>
                    {formatEligibilityStatus(selected.eligibility_status)}
                  </Badge>
                </div>
                <DialogTitle className="pt-1">{selected.title}</DialogTitle>
                <DialogDescription>{selected.provider}</DialogDescription>
              </DialogHeader>

              <div className="space-y-4 text-sm">
                <p className="text-muted-foreground">{selected.match_reason}</p>

                {selected.ranking && (
                  <section className="space-y-2 rounded-md border border-border p-3">
                    <h4 className="font-semibold">Overall rank #{selected.ranking.rank}</h4>
                    <ul className="list-disc pl-5 space-y-1 text-xs">
                      {selected.ranking.reasons.map((reason) => <li key={reason}>{reason}</li>)}
                    </ul>
                    {selected.ranking.missing_documents.length > 0 && (
                      <p className="text-xs text-muted-foreground">Missing or unconfirmed: {selected.ranking.missing_documents.join(', ')}</p>
                    )}
                  </section>
                )}
                {selected.ranking_exclusion && (
                  <p className="text-xs text-muted-foreground">Excluded from ranking: {selected.ranking_exclusion}.</p>
                )}

                <div className="grid grid-cols-2 gap-3 rounded-md border border-border p-3 text-xs">
                  <div>
                    <span className="text-muted-foreground block">Amount</span>
                    <span className="font-semibold tabular-nums">
                      {selected.amount_lkr !== null
                        ? `LKR ${selected.amount_lkr.toLocaleString()}`
                        : 'Not specified'}
                    </span>
                  </div>
                  <div>
                    <span className="text-muted-foreground block">Deadline</span>
                    <span className="font-semibold">{formatDeadline(selected.deadline_at)}</span>
                  </div>
                </div>

                <Separator />

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                    Key Requirements
                  </h4>
                  <ul className="list-disc pl-5 space-y-1 text-sm">
                    {selected.requirements.map((req) => (
                      <li key={req}>{req}</li>
                    ))}
                  </ul>
                </div>

                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-2">
                    Source Evidence
                  </h4>
                  {selected.evidence.map((ev) => (
                    <div
                      key={ev.evidence_id}
                      className="rounded-md border border-border bg-muted/30 p-3 space-y-1.5 text-xs"
                    >
                      <p className="italic text-foreground">“{ev.quote}”</p>
                      <a
                        href={ev.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-primary hover:underline inline-flex items-center gap-1 font-medium"
                      >
                        Original Source ({ev.source_id})
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
