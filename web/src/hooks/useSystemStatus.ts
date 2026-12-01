import { useQuery } from '@tanstack/react-query';
import { systemApi, uploadsApi } from '@/api/endpoints';
import { useHasRole } from '@/auth/AuthContext';
import { SYSTEM_STATUS_POLL_MS } from '@/lib/constants';

export function useSystemStatus() {
  return useQuery({
    queryKey: ['system-status'],
    queryFn: systemApi.status,
    refetchInterval: SYSTEM_STATUS_POLL_MS,
    retry: false,
  });
}

/** Kịch bản UPLOAD-<id> cho bộ chọn kịch bản (chỉ ANALYST+ xem được job) */
export function useUploadScenarios() {
  const canSee = useHasRole('ANALYST');
  return useQuery({
    queryKey: ['uploads'],
    queryFn: uploadsApi.list,
    enabled: canSee,
    staleTime: 30_000,
    select: (jobs) => jobs.filter((j) => j.state === 'COMPLETED' || j.state === 'RUNNING' || j.state === 'FAILED'),
  });
}
