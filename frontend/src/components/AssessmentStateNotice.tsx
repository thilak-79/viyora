import { AlertCircle, AlertTriangle, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import type { AssessmentResponse } from '@/types/api'

interface AssessmentStateNoticeProps {
  runId: string | null
  isLoading: boolean
  isError: boolean
  error: Error | null
  data: AssessmentResponse | undefined
  onRetry: () => void
}

export function AssessmentStateNotice({
  runId,
  isLoading,
  isError,
  error,
  data,
  onRetry,
}: AssessmentStateNoticeProps) {
  if (!runId) return null

  if (isLoading || data?.state === 'queued' || data?.state === 'running') {
    return (
      <div className="rounded-lg border border-border bg-card px-4 py-3 text-sm flex items-center gap-2.5">
        <Loader2 className="h-4 w-4 animate-spin text-primary shrink-0" />
        <span>
          Assessment <code className="font-mono text-xs">{runId.slice(0, 8)}</code> is{' '}
          <strong>{data?.state ?? 'loading'}</strong>. Polling for results...
        </span>
      </div>
    )
  }

  if (isError || data?.state === 'failed') {
    return (
      <div
        role="alert"
        className="rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive flex items-center justify-between gap-3"
      >
        <div className="flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>
            {error?.message ?? 'Assessment run failed. Please retry or update your profile.'}
          </span>
        </div>
        <Button size="sm" variant="outline" onClick={onRetry}>
          Retry
        </Button>
      </div>
    )
  }

  if (data?.state === 'partial' || (data?.warnings && data.warnings.length > 0)) {
    return (
      <div className="rounded-lg border border-warning/40 bg-warning/10 px-4 py-3 text-sm flex items-start gap-2.5">
        <AlertTriangle className="h-4 w-4 text-warning shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-medium text-foreground">
            {data.state === 'partial' ? 'Partial Assessment Results' : 'Assessment Warnings'}
          </p>
          {data.warnings.map((w, idx) => (
            <p key={idx} className="text-xs text-muted-foreground">
              {w}
            </p>
          ))}
        </div>
      </div>
    )
  }

  return null
}
