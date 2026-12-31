import { useMutation, useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/api'
import type { AssessmentRequest, OpportunityRankingPreference, ProfilePatch } from '@/types/api'
import type { ProfileInput } from '@/types/profile'

export function useHealthQuery() {
  return useQuery({
    queryKey: ['health'],
    queryFn: apiClient.getHealth,
    retry: 1,
  })
}

export function useCreateProfileMutation() {
  return useMutation({
    mutationFn: (body: ProfileInput) => apiClient.createProfile(body),
  })
}

export function usePatchProfileMutation(profileId: string | null) {
  return useMutation({
    mutationFn: (body: ProfilePatch) => {
      if (!profileId) throw new Error('No profileId available for update')
      return apiClient.patchProfile(profileId, body)
    },
  })
}

export function useCreateAssessmentMutation() {
  return useMutation({
    mutationFn: ({
      body,
      idempotencyKey,
    }: {
      body: AssessmentRequest
      idempotencyKey?: string
    }) => apiClient.createAssessment(body, idempotencyKey),
  })
}

export function useOpportunityDetailQuery(opportunityId: string | null, runId: string | null) {
  return useQuery({
    queryKey: ['opportunity', opportunityId, runId],
    queryFn: () => {
      if (!opportunityId || !runId) throw new Error('Missing opportunityId or runId')
      return apiClient.getOpportunityDetail(opportunityId, runId)
    },
    enabled: Boolean(opportunityId && runId),
    retry: 1,
  })
}

export function useAssessmentReportQuery(runId: string | null) {
  return useQuery({
    queryKey: ['assessment-report', runId],
    queryFn: () => {
      if (!runId) throw new Error('No runId')
      return apiClient.getAssessmentReportHtml(runId)
    },
    enabled: Boolean(runId),
    retry: 1,
  })
}

export function useOpportunityRankingQuery(
  runId: string | null,
  assessmentUpdatedAt: string | null,
  preferredType: OpportunityRankingPreference | null,
) {
  return useQuery({
    queryKey: ['opportunity-ranking', runId, assessmentUpdatedAt, preferredType],
    queryFn: () => {
      if (!runId || !assessmentUpdatedAt) throw new Error('No rankable assessment')
      return apiClient.getOpportunityRanking(runId, preferredType)
    },
    enabled: Boolean(runId && assessmentUpdatedAt),
    retry: false,
    staleTime: 0,
    refetchOnWindowFocus: true,
  })
}

export function useAssessmentQuery(runId: string | null) {
  return useQuery({
    queryKey: ['assessment', runId],
    queryFn: () => {
      if (!runId) throw new Error('No runId')
      return apiClient.getAssessment(runId)
    },
    enabled: Boolean(runId),
    retry: 2,
    refetchInterval: (query) => {
      const state = query.state.data?.state
      if (state === 'queued' || state === 'running') {
        return 2000
      }
      return false
    },
  })
}
