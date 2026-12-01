package com.endpointad.api.audit;

import com.endpointad.api.common.JsonColumns;
import com.endpointad.api.common.PageRequestParams;
import com.endpointad.api.common.PageResponse;
import com.endpointad.api.common.SqlWhere;
import com.endpointad.api.common.TimeRange;
import com.endpointad.api.config.Roles;
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** GET /api/v1/admin/audit – xem nhật ký audit (Bảng 72, ADMIN). */
@RestController
@RequestMapping("/api/v1/admin/audit")
@PreAuthorize(Roles.ADMIN)
public class AuditController {

    /** Một dòng audit_log. */
    public record AuditEntry(long id, Instant ts, String actor, String action, String target, JsonNode before,
                             JsonNode after, String ip, String traceId) {}

    private static final Map<String, String> SORTS = Map.of("ts", "ts", "id", "id");

    private final NamedParameterJdbcTemplate jdbc;
    private final JsonColumns json;

    public AuditController(NamedParameterJdbcTemplate jdbc, JsonColumns json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @GetMapping
    public PageResponse<AuditEntry> list(@RequestParam(required = false) String actor,
                                         @RequestParam(required = false) String action,
                                         @RequestParam(required = false) String from,
                                         @RequestParam(required = false) String to,
                                         @RequestParam(required = false) Integer page,
                                         @RequestParam(required = false) Integer size,
                                         @RequestParam(required = false) String sort) {
        PageRequestParams paging = PageRequestParams.parse(page, size, sort, SORTS, "ts,desc");
        TimeRange range = TimeRange.parse(from, to);
        SqlWhere where = new SqlWhere()
                .add("actor = :actor", "actor", blankToNull(actor))
                .add("action = :action", "action", blankToNull(action))
                .add("ts >= :from", "from", range.from())
                .add("ts < :to", "to", range.to());
        Long total = jdbc.queryForObject("SELECT count(*) FROM audit_log" + where.sql(), where.params(), Long.class);
        where.param("limit", paging.size()).param("offset", paging.offset());
        List<AuditEntry> rows = jdbc.query("SELECT id, ts, actor, action, target, before::text, after::text, ip, "
                        + "trace_id FROM audit_log" + where.sql() + " ORDER BY " + paging.orderBy()
                        + " LIMIT :limit OFFSET :offset", where.params(),
                (rs, i) -> new AuditEntry(rs.getLong(1), rs.getTimestamp(2).toInstant(), rs.getString(3),
                        rs.getString(4), rs.getString(5), json.parse(rs.getString(6)), json.parse(rs.getString(7)),
                        rs.getString(8), rs.getString(9)));
        return PageResponse.of(rows, paging, total == null ? 0 : total);
    }

    private static String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value;
    }
}
