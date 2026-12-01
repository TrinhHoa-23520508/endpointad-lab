package com.endpointad.api.common;

import java.util.Map;
import java.util.Set;

/**
 * Tham số phân trang + sắp xếp đã kiểm (FLT, Bảng 7): size ∈ {20, 50, 100}, sort chỉ theo cột cho phép.
 * {@code orderBy} là biểu thức SQL lấy từ whitelist, không bao giờ từ đầu vào người dùng.
 */
public record PageRequestParams(int page, int size, String orderBy) {

    public static final Set<Integer> ALLOWED_SIZES = Set.of(20, 50, 100);

    public long offset() {
        return (long) page * size;
    }

    /**
     * @param sortColumns ánh xạ tên sort công khai → biểu thức SQL
     * @param defaultSort ví dụ "lastTs,desc"
     */
    public static PageRequestParams parse(Integer page, Integer size, String sort,
                                          Map<String, String> sortColumns, String defaultSort) {
        int p = page == null ? 0 : page;
        int s = size == null ? 20 : size;
        if (p < 0) {
            throw ApiException.invalid("page", ">= 0");
        }
        if (!ALLOWED_SIZES.contains(s)) {
            throw ApiException.invalid("size", "20|50|100");
        }
        String[] parts = (sort == null || sort.isBlank() ? defaultSort : sort).split(",");
        String column = sortColumns.get(parts[0].trim());
        if (column == null) {
            throw ApiException.invalid("sort", "allowed: " + String.join(",", sortColumns.keySet()));
        }
        String direction = parts.length > 1 ? parts[1].trim().toLowerCase() : "desc";
        if (!direction.equals("asc") && !direction.equals("desc")) {
            throw ApiException.invalid("sort", "direction asc|desc");
        }
        return new PageRequestParams(p, s, column + " " + direction + " NULLS LAST");
    }
}
