package com.endpointad.api.common;

import java.util.List;

/** Trang kết quả {content, page, size, totalElements, totalPages} (API_CONTRACT §0). */
public record PageResponse<T>(List<T> content, int page, int size, long totalElements, int totalPages) {

    public static <T> PageResponse<T> of(List<T> content, PageRequestParams params, long total) {
        int pages = (int) ((total + params.size() - 1) / params.size());
        return new PageResponse<>(content, params.page(), params.size(), total, pages);
    }
}
