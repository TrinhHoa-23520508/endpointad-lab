import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { alertsApi } from '@/api/endpoints';
import { errorMessage } from '@/api/errors';
import type { AlertStatus } from '@/api/types';
import { STATUS_LABEL } from '@/lib/constants';

export function useAlertStatusMutation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (v: { id: string; status: AlertStatus; note?: string }) => alertsApi.setStatus(v.id, v.status, v.note),
    onSuccess: (alert) => {
      toast.success(`Đã chuyển cảnh báo sang “${STATUS_LABEL[alert.status]}”.`);
      void queryClient.invalidateQueries({ queryKey: ['alerts'] });
      void queryClient.invalidateQueries({ queryKey: ['alert', alert.id] });
      void queryClient.invalidateQueries({ queryKey: ['overview'] });
    },
  });
}

export function useBatchStatusMutation(onDone: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (v: { ids: string[]; status: AlertStatus; note?: string }) => alertsApi.batchStatus(v.ids, v.status, v.note),
    onSuccess: (res) => {
      if (res.updated.length) toast.success(`Đã cập nhật ${res.updated.length} cảnh báo.`);
      if (res.failed.length) {
        const codes = [...new Set(res.failed.map((f) => f.code))];
        toast.warning(`${res.failed.length} cảnh báo không cập nhật được: ${codes.map((c) => errorMessage(c, c)).join(' ')}`);
      }
      onDone();
      void queryClient.invalidateQueries({ queryKey: ['alerts'] });
      void queryClient.invalidateQueries({ queryKey: ['overview'] });
    },
  });
}
