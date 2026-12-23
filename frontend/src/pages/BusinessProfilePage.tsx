import { useState } from 'react'
import { Check, ChevronLeft, ChevronRight, Plus, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { useProfile } from '@/context/ProfileContext'
import {
  useCreateAssessmentMutation,
  useCreateProfileMutation,
  usePatchProfileMutation,
} from '@/hooks/useAssessment'
import {
  CANONICAL_DOCUMENTS,
  DISTRICTS,
  EMPTY_PROFILE_INPUT,
  SECTORS,
  type BusinessStage,
  type ProfileInput,
} from '@/types/profile'
import { formatDocumentLabel } from '@/lib/labels'
import { cn } from '@/lib/utils'

const STEPS = [
  { id: 1, title: 'Core Identity', subtitle: 'Name, sector, stage & registration' },
  { id: 2, title: 'Business Idea', subtitle: 'Value proposition & operations' },
  { id: 3, title: 'Financials', subtitle: 'Capital, revenue, costs & tenure' },
  { id: 4, title: 'Documents & Review', subtitle: 'Available records & final check' },
] as const

type FormErrors = Partial<Record<keyof ProfileInput, string>>

function parseNullableInt(raw: string): number | null {
  const trimmed = raw.trim()
  if (trimmed === '') return null
  const num = Number(trimmed)
  if (!Number.isFinite(num) || !Number.isInteger(num)) return NaN
  return num
}

function parseNullableFloat(raw: string): number | null {
  const trimmed = raw.trim()
  if (trimmed === '') return null
  const num = Number(trimmed)
  if (!Number.isFinite(num)) return NaN
  return num
}

function formatLkr(value: number | null): string {
  if (value === null) return 'Not provided (unknown)'
  return `LKR ${value.toLocaleString()}`
}

export function BusinessProfilePage() {
  const { profile, profileId, dataSourceMode, setProfile, setProfileId, setRunId } = useProfile()
  const createProfile = useCreateProfileMutation()
  const patchProfile = usePatchProfileMutation(profileId)
  const createAssessment = useCreateAssessmentMutation()
  const [apiError, setApiError] = useState<string | null>(null)
  const [step, setStep] = useState(1)
  const [form, setForm] = useState<ProfileInput>(profile ?? EMPTY_PROFILE_INPUT)
  const [errors, setErrors] = useState<FormErrors>({})
  const [savedNotice, setSavedNotice] = useState(false)
  const [customDoc, setCustomDoc] = useState('')

  // Keep raw string inputs for numeric fields so empty string stays null rather than 0
  const [numInputs, setNumInputs] = useState({
    capital_lkr: form.capital_lkr !== null ? String(form.capital_lkr) : '',
    loan_request_lkr: form.loan_request_lkr !== null ? String(form.loan_request_lkr) : '',
    monthly_revenue_lkr: form.monthly_revenue_lkr !== null ? String(form.monthly_revenue_lkr) : '',
    monthly_cost_lkr: form.monthly_cost_lkr !== null ? String(form.monthly_cost_lkr) : '',
    years_operating: form.years_operating !== null ? String(form.years_operating) : '',
  })

  const validateStep = (targetStep: number): boolean => {
    const nextErrors: FormErrors = {}

    if (targetStep === 1) {
      if (!form.sector.trim()) {
        nextErrors.sector = 'Please select or enter a business sector.'
      } else if (form.sector.trim().length > 200) {
        nextErrors.sector = 'Sector must be 200 characters or fewer.'
      }
      if (form.business_name && form.business_name.trim().length > 200) {
        nextErrors.business_name = 'Business name must be 200 characters or fewer.'
      }
    }

    if (targetStep === 2) {
      const ideaTrimmed = form.idea.trim()
      if (!ideaTrimmed) {
        nextErrors.idea = 'Please describe your business idea or operations.'
      } else if (ideaTrimmed.length > 2000) {
        nextErrors.idea = 'Business idea must be 2000 characters or fewer.'
      }
    }

    if (targetStep === 3) {
      const intFields: Array<
        ['capital_lkr' | 'loan_request_lkr' | 'monthly_revenue_lkr' | 'monthly_cost_lkr', string]
      > = [
        ['capital_lkr', 'Available capital'],
        ['loan_request_lkr', 'Requested loan amount'],
        ['monthly_revenue_lkr', 'Monthly revenue'],
        ['monthly_cost_lkr', 'Monthly expenses'],
      ]

      for (const [key, label] of intFields) {
        const parsed = parseNullableInt(numInputs[key])
        if (parsed !== null) {
          if (Number.isNaN(parsed) || parsed < 0 || parsed > 1e12) {
            nextErrors[key] = `${label} must be a whole number between 0 and 1,000,000,000,000.`
          }
        }
      }

      const years = parseNullableFloat(numInputs.years_operating)
      if (years !== null) {
        if (Number.isNaN(years) || years < 0 || years > 300) {
          nextErrors.years_operating = 'Years operating must be between 0 and 300.'
        }
      }
    }

    setErrors(nextErrors)
    return Object.keys(nextErrors).length === 0
  }

  const syncNumericFields = (): ProfileInput => {
    const updated: ProfileInput = {
      ...form,
      business_name: form.business_name?.trim() || null,
      sector: form.sector.trim(),
      idea: form.idea.trim(),
      district: form.district?.trim() || null,
      capital_lkr: parseNullableInt(numInputs.capital_lkr),
      loan_request_lkr: parseNullableInt(numInputs.loan_request_lkr),
      monthly_revenue_lkr: parseNullableInt(numInputs.monthly_revenue_lkr),
      monthly_cost_lkr: parseNullableInt(numInputs.monthly_cost_lkr),
      years_operating: parseNullableFloat(numInputs.years_operating),
    }
    setForm(updated)
    return updated
  }

  const handleNext = () => {
    setSavedNotice(false)
    if (!validateStep(step)) return
    if (step === 3) {
      syncNumericFields()
    }
    setStep((prev) => Math.min(prev + 1, STEPS.length))
  }

  const handleBack = () => {
    setSavedNotice(false)
    setErrors({})
    setStep((prev) => Math.max(prev - 1, 1))
  }

  const handleSave = async () => {
    if (!validateStep(1) || !validateStep(2) || !validateStep(3)) return
    const payload = syncNumericFields()
    setApiError(null)
    setProfile(payload)

    if (dataSourceMode === 'mock') {
      setSavedNotice(true)
      return
    }

    try {
      const saved = profileId
        ? await patchProfile.mutateAsync(payload)
        : await createProfile.mutateAsync(payload)
      setProfileId(saved.profile_id)
      const accepted = await createAssessment.mutateAsync({
        body: { profile_id: saved.profile_id },
      })
      setRunId(accepted.run_id)
      setSavedNotice(true)
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'Failed to save profile to backend.')
    }
  }

  const toggleDocument = (doc: string) => {
    setForm((prev) => {
      const current = prev.documents ?? []
      const exists = current.includes(doc)
      const next = exists ? current.filter((d) => d !== doc) : [...current, doc]
      return { ...prev, documents: next }
    })
  }

  const addCustomDocument = () => {
    const trimmed = customDoc.trim()
    if (!trimmed) return
    setForm((prev) => {
      const current = prev.documents ?? []
      if (current.includes(trimmed) || current.length >= 100) return prev
      return { ...prev, documents: [...current, trimmed] }
    })
    setCustomDoc('')
  }

  const progressPct = Math.round((step / STEPS.length) * 100)

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">
            Business Profile
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Complete your business details to power eligibility, financial, and readiness assessments.
          </p>
        </div>
        <Badge variant={profile ? 'default' : 'secondary'} className="w-fit">
          {profile ? 'Profile Saved' : 'Draft'}
        </Badge>
      </div>

      {/* Progress Indicator */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex items-center justify-between text-xs text-muted-foreground mb-2">
            <span>
              Step {step} of {STEPS.length}: <strong className="text-foreground">{STEPS[step - 1].title}</strong>
            </span>
            <span className="tabular-nums font-medium">{progressPct}%</span>
          </div>
          <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
            <div
              className="h-full bg-primary transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-2">
            {STEPS.map((s) => {
              const isCompleted = s.id < step
              const isCurrent = s.id === step
              return (
                <div
                  key={s.id}
                  className={cn(
                    'flex items-center gap-2 rounded-md border px-2.5 py-2 text-xs transition-colors',
                    isCurrent && 'border-primary bg-accent/60 text-accent-foreground font-medium',
                    isCompleted && 'border-border bg-muted/50 text-foreground',
                    !isCurrent && !isCompleted && 'border-border text-muted-foreground',
                  )}
                >
                  <span
                    className={cn(
                      'flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-medium',
                      isCurrent && 'bg-primary text-primary-foreground',
                      isCompleted && 'bg-primary/15 text-primary',
                      !isCurrent && !isCompleted && 'bg-muted text-muted-foreground',
                    )}
                  >
                    {isCompleted ? <Check className="h-3 w-3" /> : s.id}
                  </span>
                  <span className="truncate">{s.title}</span>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>

      {savedNotice && (
        <div
          role="status"
          className="rounded-lg border border-success/30 bg-success/10 px-4 py-3 text-sm text-foreground flex items-center justify-between"
        >
          <span>
            {dataSourceMode === 'mock'
              ? 'Business profile saved to local mock state.'
              : 'Business profile saved and assessment queued.'}
          </span>
          <Badge variant="outline" className="border-success/40 text-success">
            Synced
          </Badge>
        </div>
      )}

      {apiError && (
        <div
          role="alert"
          className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <strong>Backend Error:</strong> {apiError}
        </div>
      )}

      {/* Step Content */}
      <Card>
        <CardHeader>
          <CardTitle>{STEPS[step - 1].title}</CardTitle>
          <CardDescription>{STEPS[step - 1].subtitle}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {step === 1 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="business_name">Business Name (Optional)</Label>
                <Input
                  id="business_name"
                  placeholder="e.g. Serendib Agro Exports (Pvt) Ltd"
                  value={form.business_name ?? ''}
                  onChange={(e) =>
                    setForm((prev) => ({
                      ...prev,
                      business_name: e.target.value === '' ? null : e.target.value,
                    }))
                  }
                />
                {errors.business_name && (
                  <p className="text-xs text-destructive">{errors.business_name}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="sector">
                  Sector <span className="text-destructive">*</span>
                </Label>
                <Select
                  value={form.sector || undefined}
                  onValueChange={(val) => {
                    setForm((prev) => ({ ...prev, sector: val ?? '' }))
                    setErrors((prev) => ({ ...prev, sector: undefined }))
                  }}
                >
                  <SelectTrigger id="sector">
                    <SelectValue placeholder="Select a sector" />
                  </SelectTrigger>
                  <SelectContent>
                    {SECTORS.map((sector) => (
                      <SelectItem key={sector} value={sector}>
                        {sector}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {errors.sector && <p className="text-xs text-destructive">{errors.sector}</p>}
              </div>

              <div className="space-y-2">
                <Label htmlFor="district">District (Optional)</Label>
                <Select
                  value={form.district ?? '__unknown__'}
                  onValueChange={(val) =>
                    setForm((prev) => ({
                      ...prev,
                      district: val === '__unknown__' ? null : val,
                    }))
                  }
                >
                  <SelectTrigger id="district">
                    <SelectValue placeholder="Select a district" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__unknown__">Not specified (Unknown)</SelectItem>
                    {DISTRICTS.map((d) => (
                      <SelectItem key={d} value={d}>
                        {d}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="business_stage">
                  Business Stage <span className="text-destructive">*</span>
                </Label>
                <Select
                  value={form.business_stage}
                  onValueChange={(val) =>
                    setForm((prev) => ({ ...prev, business_stage: val as BusinessStage }))
                  }
                >
                  <SelectTrigger id="business_stage">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="idea">Idea / Pre-revenue</SelectItem>
                    <SelectItem value="operating">Operating</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label htmlFor="registered">Registration Status</Label>
                <Select
                  value={
                    form.registered === null
                      ? 'unknown'
                      : form.registered
                        ? 'yes'
                        : 'no'
                  }
                  onValueChange={(val) =>
                    setForm((prev) => ({
                      ...prev,
                      registered: val === 'unknown' ? null : val === 'yes',
                    }))
                  }
                >
                  <SelectTrigger id="registered">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="unknown">Unknown / Not sure</SelectItem>
                    <SelectItem value="yes">Registered</SelectItem>
                    <SelectItem value="no">Not registered</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label htmlFor="idea">
                  Business Idea &amp; Operations <span className="text-destructive">*</span>
                </Label>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {form.idea.length} / 2000
                </span>
              </div>
              <textarea
                id="idea"
                rows={6}
                placeholder="Describe what your business does, your target customers, and how you plan to use financing or tenders..."
                value={form.idea}
                onChange={(e) => {
                  setForm((prev) => ({ ...prev, idea: e.target.value }))
                  setErrors((prev) => ({ ...prev, idea: undefined }))
                }}
                className="flex w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
              />
              {errors.idea && <p className="text-xs text-destructive">{errors.idea}</p>}
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <p className="text-xs text-muted-foreground">
                Leave any field blank if unknown — blank fields are preserved as <code className="font-mono">null</code> rather than zero.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                <div className="space-y-2">
                  <Label htmlFor="capital_lkr">Available Capital (LKR)</Label>
                  <Input
                    id="capital_lkr"
                    type="number"
                    min={0}
                    step={1}
                    placeholder="Unknown"
                    value={numInputs.capital_lkr}
                    onChange={(e) =>
                      setNumInputs((prev) => ({ ...prev, capital_lkr: e.target.value }))
                    }
                  />
                  {errors.capital_lkr && (
                    <p className="text-xs text-destructive">{errors.capital_lkr}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <Label htmlFor="loan_request_lkr">Requested Loan Amount (LKR)</Label>
                  <Input
                    id="loan_request_lkr"
                    type="number"
                    min={0}
                    step={1}
                    placeholder="Unknown"
                    value={numInputs.loan_request_lkr}
                    onChange={(e) =>
                      setNumInputs((prev) => ({ ...prev, loan_request_lkr: e.target.value }))
                    }
                  />
                  {errors.loan_request_lkr && (
                    <p className="text-xs text-destructive">{errors.loan_request_lkr}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <Label htmlFor="monthly_revenue_lkr">Monthly Revenue (LKR)</Label>
                  <Input
                    id="monthly_revenue_lkr"
                    type="number"
                    min={0}
                    step={1}
                    placeholder="Unknown"
                    value={numInputs.monthly_revenue_lkr}
                    onChange={(e) =>
                      setNumInputs((prev) => ({ ...prev, monthly_revenue_lkr: e.target.value }))
                    }
                  />
                  {errors.monthly_revenue_lkr && (
                    <p className="text-xs text-destructive">{errors.monthly_revenue_lkr}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <Label htmlFor="monthly_cost_lkr">Monthly Expenses (LKR)</Label>
                  <Input
                    id="monthly_cost_lkr"
                    type="number"
                    min={0}
                    step={1}
                    placeholder="Unknown"
                    value={numInputs.monthly_cost_lkr}
                    onChange={(e) =>
                      setNumInputs((prev) => ({ ...prev, monthly_cost_lkr: e.target.value }))
                    }
                  />
                  {errors.monthly_cost_lkr && (
                    <p className="text-xs text-destructive">{errors.monthly_cost_lkr}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <Label htmlFor="years_operating">Years Operating</Label>
                  <Input
                    id="years_operating"
                    type="number"
                    min={0}
                    max={300}
                    step="0.5"
                    placeholder="Unknown"
                    value={numInputs.years_operating}
                    onChange={(e) =>
                      setNumInputs((prev) => ({ ...prev, years_operating: e.target.value }))
                    }
                  />
                  {errors.years_operating && (
                    <p className="text-xs text-destructive">{errors.years_operating}</p>
                  )}
                </div>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-6">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <Label>Available Documents</Label>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setForm((prev) => ({ ...prev, documents: null }))}
                    className="h-7 text-xs text-muted-foreground"
                  >
                    Mark as unknown (null)
                  </Button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {CANONICAL_DOCUMENTS.map((doc) => {
                    const selected = form.documents?.includes(doc.id) ?? false
                    return (
                      <button
                        key={doc.id}
                        type="button"
                        onClick={() => toggleDocument(doc.id)}
                        className={cn(
                          'flex items-center justify-between rounded-md border px-3 py-2 text-left text-sm transition-colors',
                          selected
                            ? 'border-primary bg-accent text-accent-foreground font-medium'
                            : 'border-border bg-card text-foreground hover:bg-muted/50',
                        )}
                      >
                        <span className="truncate">{doc.label}</span>
                        {selected && <Check className="h-4 w-4 shrink-0 text-primary" />}
                      </button>
                    )
                  })}
                </div>

                <div className="flex gap-2 pt-1">
                  <Input
                    placeholder="Add another document..."
                    value={customDoc}
                    onChange={(e) => setCustomDoc(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault()
                        addCustomDocument()
                      }
                    }}
                  />
                  <Button type="button" variant="outline" onClick={addCustomDocument}>
                    <Plus className="h-4 w-4 mr-1" />
                    Add
                  </Button>
                </div>

                {form.documents && form.documents.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {form.documents.map((doc) => (
                      <Badge key={doc} variant="secondary" className="gap-1 pr-1">
                        {formatDocumentLabel(doc)}
                        <button
                          type="button"
                          onClick={() => toggleDocument(doc)}
                          aria-label={`Remove ${doc}`}
                          className="rounded-full p-0.5 hover:bg-muted"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </Badge>
                    ))}
                  </div>
                )}
              </div>

              <Separator />

              {/* Review Summary */}
              <div className="space-y-3">
                <h3 className="text-sm font-semibold text-foreground">Profile Summary</h3>
                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm rounded-lg border border-border bg-muted/30 p-4">
                  <div>
                    <dt className="text-xs text-muted-foreground">Business Name</dt>
                    <dd className="font-medium">{form.business_name ?? 'Not provided (unknown)'}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Sector</dt>
                    <dd className="font-medium">{form.sector || '—'}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">District</dt>
                    <dd className="font-medium">{form.district ?? 'Not provided (unknown)'}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Business Stage</dt>
                    <dd className="font-medium capitalize">{form.business_stage}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Registration Status</dt>
                    <dd className="font-medium">
                      {form.registered === null
                        ? 'Unknown'
                        : form.registered
                          ? 'Registered'
                          : 'Not registered'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Years Operating</dt>
                    <dd className="font-medium tabular-nums">
                      {form.years_operating !== null
                        ? `${form.years_operating} years`
                        : 'Not provided (unknown)'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Available Capital</dt>
                    <dd className="font-medium tabular-nums">{formatLkr(form.capital_lkr)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Requested Loan</dt>
                    <dd className="font-medium tabular-nums">{formatLkr(form.loan_request_lkr)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Monthly Revenue</dt>
                    <dd className="font-medium tabular-nums">
                      {formatLkr(form.monthly_revenue_lkr)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-muted-foreground">Monthly Expenses</dt>
                    <dd className="font-medium tabular-nums">{formatLkr(form.monthly_cost_lkr)}</dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs text-muted-foreground">Business Idea</dt>
                    <dd className="mt-0.5 text-foreground whitespace-pre-line">{form.idea || '—'}</dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs text-muted-foreground">Documents</dt>
                    <dd className="mt-0.5 font-medium">
                      {form.documents === null
                        ? 'Unknown (null)'
                        : form.documents.length === 0
                          ? 'None selected'
                          : form.documents.map(formatDocumentLabel).join(', ')}
                    </dd>
                  </div>
                </dl>
              </div>
            </div>
          )}

          {/* Navigation Footer */}
          <div className="flex items-center justify-between pt-4 border-t border-border">
            <Button
              type="button"
              variant="outline"
              onClick={handleBack}
              disabled={step === 1}
            >
              <ChevronLeft className="h-4 w-4 mr-1" />
              Back
            </Button>

            {step < STEPS.length ? (
              <Button type="button" onClick={handleNext}>
                Next
                <ChevronRight className="h-4 w-4 ml-1" />
              </Button>
            ) : (
              <Button type="button" onClick={handleSave}>
                <Check className="h-4 w-4 mr-1" />
                Save Business Profile
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
