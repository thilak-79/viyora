import 'leaflet/dist/leaflet.css'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ExternalLink, MapPin, Search } from 'lucide-react'
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import { AssessmentStateNotice } from '@/components/AssessmentStateNotice'
import { Badge } from '@/components/ui/badge'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { useProfile } from '@/context/ProfileContext'
import { useAssessmentQuery } from '@/hooks/useAssessment'

interface MockCompetitor {
  id: string
  name: string
  district: string
  sector: string
  lat: number
  lng: number
  positioning: string
  tier: 'Direct' | 'Indirect'
}

const MOCK_COMPETITORS: MockCompetitor[] = [
  {
    id: 'comp-1',
    name: 'Lanka Green Foods (Pvt) Ltd',
    district: 'Colombo',
    sector: 'Food & Beverage',
    lat: 6.9271,
    lng: 79.8612,
    positioning: 'Export-certified organic packaging & wholesale distribution.',
    tier: 'Direct',
  },
  {
    id: 'comp-2',
    name: 'Kandy Highland Agro',
    district: 'Kandy',
    sector: 'Agriculture & Agribusiness',
    lat: 7.2906,
    lng: 80.6337,
    positioning: 'Regional contract farming and spice processing.',
    tier: 'Direct',
  },
  {
    id: 'comp-3',
    name: 'Southern Logistics Hub',
    district: 'Galle',
    sector: 'Logistics & Transport',
    lat: 6.0535,
    lng: 80.221,
    positioning: 'Cold-chain transport serving southern ports.',
    tier: 'Indirect',
  },
  {
    id: 'comp-4',
    name: 'Gampaha Tech Solutions',
    district: 'Gampaha',
    sector: 'ICT & Software',
    lat: 7.0873,
    lng: 79.9924,
    positioning: 'SME ERP & municipal digital procurement vendor.',
    tier: 'Direct',
  },
]

export function CompetitorAnalysisPage() {
  const { profile, runId, dataSourceMode } = useProfile()
  const assessment = useAssessmentQuery(dataSourceMode === 'api' ? runId : null)
  const [search, setSearch] = useState('')
  const [districtFilter, setDistrictFilter] = useState<string>(
    dataSourceMode === 'mock' ? (profile?.district ?? 'all') : 'all',
  )

  const liveCompetitors: MockCompetitor[] =
    dataSourceMode === 'api' && assessment.data
      ? assessment.data.competitors.map((c, idx) => ({
          id: `live-comp-${idx}`,
          name: c.name,
          district: c.category,
          sector: c.category,
          lat: c.lat,
          lng: c.lon,
          positioning: c.source_url,
          tier: 'Direct',
        }))
      : []

  const sourceList = dataSourceMode === 'mock' ? MOCK_COMPETITORS : liveCompetitors

  const districts = useMemo(
    () => Array.from(new Set(sourceList.map((c) => c.district))),
    [sourceList],
  )

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return sourceList.filter((c) => {
      if (districtFilter !== 'all' && c.district !== districtFilter) return false
      if (q && !`${c.name} ${c.sector} ${c.positioning}`.toLowerCase().includes(q)) {
        return false
      }
      return true
    })
  }, [sourceList, search, districtFilter])

  if (dataSourceMode === 'api' && !runId) {
    return (
      <Card>
        <CardContent className="py-12 text-center space-y-3">
          <p className="text-sm font-medium text-foreground">No active assessment yet</p>
          <p className="text-xs text-muted-foreground">
            Save your Business Profile to run an assessment and discover regional competitors.
          </p>
          <Link to="/business-profile" className={buttonVariants({ size: 'sm' })}>
            Go to Business Profile
          </Link>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-2xl font-semibold tracking-tight text-foreground">
              Competitor Analysis
            </h2>
            <Badge variant="outline" className="text-xs">
              {dataSourceMode === 'mock'
                ? 'Mock Data'
                : assessment.data?.data_mode === 'demo'
                  ? 'Demo Data'
                  : assessment.data?.data_mode === 'live'
                    ? 'Live Data'
                    : 'Awaiting assessment'}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Geographic footprint and positioning of regional peers on OpenStreetMap.
          </p>
        </div>
      </div>

      {dataSourceMode === 'api' && (
        <AssessmentStateNotice
          runId={runId}
          isLoading={assessment.isLoading}
          isError={assessment.isError}
          error={assessment.error}
          data={assessment.data}
          onRetry={() => assessment.refetch()}
        />
      )}

      <Card>
        <CardContent className="pt-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="relative">
              <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-1/2 -translate-y-1/2" />
              <Input
                placeholder="Search competitor, sector..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>

            <Select
              value={districtFilter}
              onValueChange={(val) => setDistrictFilter(val ?? 'all')}
            >
              <SelectTrigger>
                <SelectValue placeholder="Filter by district" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Districts</SelectItem>
                {districts.map((d) => (
                  <SelectItem key={d} value={d}>
                    {d}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2 overflow-hidden">
          <CardHeader>
            <CardTitle className="text-base">Competitor Locations</CardTitle>
            <CardDescription>Interactive OpenStreetMap view</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            <div className="h-[380px] w-full">
              <MapContainer
                center={[7.2, 80.1]}
                zoom={7}
                scrollWheelZoom={false}
                className="h-full w-full z-10"
              >
                <TileLayer
                  attribution="&copy; OpenStreetMap contributors"
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                {filtered.map((comp) => (
                  <CircleMarker
                    key={comp.id}
                    center={[comp.lat, comp.lng]}
                    radius={9}
                    pathOptions={{
                      color: '#047857',
                      fillColor: '#10b981',
                      fillOpacity: 0.75,
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1">
                        <p className="font-semibold">{comp.name}</p>
                        <p>{comp.district} • {comp.sector}</p>
                        <p>{comp.positioning}</p>
                      </div>
                    </Popup>
                  </CircleMarker>
                ))}
              </MapContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Competitor List</CardTitle>
            <CardDescription>{filtered.length} peers shown</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {sourceList.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No competitor data available for this assessment.
              </p>
            ) : filtered.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No competitors match the current filter.
              </p>
            ) : (
              filtered.map((comp) => (
                <div key={comp.id} className="rounded-lg border border-border p-3 space-y-1.5">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium text-foreground">{comp.name}</p>
                    <Badge variant={comp.tier === 'Direct' ? 'default' : 'secondary'}>
                      {comp.tier}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground flex items-center gap-1">
                    <MapPin className="h-3 w-3" />
                    {comp.district} • {comp.sector}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {dataSourceMode === 'api' ? (
                      <a
                        href={comp.positioning}
                        target="_blank"
                        rel="noreferrer"
                        className="text-primary hover:underline inline-flex items-center gap-1"
                      >
                        Source <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : (
                      comp.positioning
                    )}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
