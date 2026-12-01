package com.endpointad.api.common;

import java.sql.Timestamp;
import java.util.ArrayList;
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

/** Gom điều kiện WHERE tham số hóa (không ghép đầu vào người dùng vào SQL). */
public final class SqlWhere {

    private final List<String> conditions = new ArrayList<>();
    private final MapSqlParameterSource params = new MapSqlParameterSource();

    public SqlWhere add(String condition) {
        conditions.add(condition);
        return this;
    }

    public SqlWhere add(String condition, String name, Object value) {
        if (value != null) {
            conditions.add(condition);
            params.addValue(name, value instanceof java.time.Instant i ? Timestamp.from(i) : value);
        }
        return this;
    }

    public SqlWhere param(String name, Object value) {
        params.addValue(name, value);
        return this;
    }

    public MapSqlParameterSource params() {
        return params;
    }

    public String sql() {
        return conditions.isEmpty() ? "" : " WHERE " + String.join(" AND ", conditions);
    }

    public String and() {
        return conditions.isEmpty() ? "" : " AND " + String.join(" AND ", conditions);
    }

    /** Escape ký tự đặc biệt LIKE để tìm kiếm chuỗi con an toàn. */
    public static String likeContains(String q) {
        return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%";
    }
}
