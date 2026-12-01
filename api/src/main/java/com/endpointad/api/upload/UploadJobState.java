package com.endpointad.api.upload;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

/** Máy trạng thái UploadJob (SRS §6.2). */
public enum UploadJobState {
    VALIDATING, QUEUED, RUNNING, COMPLETED, FAILED, REJECTED;

    private static final Map<UploadJobState, Set<UploadJobState>> ALLOWED = Map.of(
            VALIDATING, EnumSet.of(QUEUED, REJECTED),
            QUEUED, EnumSet.of(RUNNING),
            RUNNING, EnumSet.of(COMPLETED, FAILED),
            COMPLETED, EnumSet.noneOf(UploadJobState.class),
            FAILED, EnumSet.noneOf(UploadJobState.class),
            REJECTED, EnumSet.noneOf(UploadJobState.class));

    public UploadJobState transitionTo(UploadJobState target) {
        if (this != target && !ALLOWED.get(this).contains(target)) {
            throw new ApiException(ErrorCode.JOB_INVALID_STATE, "Không thể chuyển " + this + " → " + target);
        }
        return target;
    }

    /** Chỉ xóa được job đã kết thúc (RUNNING → JOB_INVALID_STATE). */
    public boolean deletable() {
        return this == COMPLETED || this == FAILED || this == REJECTED;
    }
}
