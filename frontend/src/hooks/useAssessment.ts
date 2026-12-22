import { useMutation, useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/api'
import type { AssessmentRequest, ProfilePatch } from '@/types/api'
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
