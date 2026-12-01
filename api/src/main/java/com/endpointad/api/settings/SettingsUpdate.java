package com.endpointad.api.settings;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import java.util.ArrayList;
import java.util.List;

/** Yêu cầu PUT /settings; validate() áp quy tắc SET của Bảng 7. */
public record SettingsUpdate(Double b1, Double b2, Double b3, Integer groupingWindowSeconds) {

    public static final int MIN_WINDOW_SECONDS = 10;
    public static final int MAX_WINDOW_SECONDS = 600;

    public void validate() {
        List<ApiException.FieldError> errors = new ArrayList<>();
        if (b1 == null || b2 == null || b3 == null) {
            errors.add(new ApiException.FieldError("b1,b2,b3", "required"));
        } else if (!(0 < b1 && b1 < b2 && b2 < b3 && b3 < 1)) {
            errors.add(new ApiException.FieldError("b1,b2,b3", "must satisfy 0 < b1 < b2 < b3 < 1"));
        }
        if (groupingWindowSeconds == null
                || groupingWindowSeconds < MIN_WINDOW_SECONDS || groupingWindowSeconds > MAX_WINDOW_SECONDS) {
            errors.add(new ApiException.FieldError("groupingWindowSeconds", "must be 10..600"));
        }
        if (!errors.isEmpty()) {
            throw new ApiException(ErrorCode.INPUT_INVALID, ErrorCode.INPUT_INVALID.defaultMessage(), errors);
        }
    }
}
