package com.endpointad.api.analytics;

import com.endpointad.api.common.Scenario;
import com.endpointad.api.common.SqlWhere;
import com.endpointad.api.common.TimeRange;

/** Phạm vi dashboard (scenario + khoảng thời gian) → điều kiện SQL cho bảng event (e) và alert (a). */
public record DashboardScope(Scenario scenario, TimeRange range) {

    public static DashboardScope parse(String scenario, String from, String to) {
        return new DashboardScope(Scenario.parse(scenario), TimeRange.parse(from, to));
    }

    public SqlWhere events() {
        SqlWhere where = new SqlWhere();
        if (!scenario.isAll()) {
            where.add("e.scenario = :scenario", "scenario", scenario.value());
        }
        return where.add("e.ts >= :from", "from", range.from()).add("e.ts < :to", "to", range.to());
    }

    public SqlWhere alerts() {
        SqlWhere where = new SqlWhere();
        if (!scenario.isAll()) {
            where.add("a.scenario = :scenario", "scenario", scenario.value());
        }
        return where.add("a.last_ts >= :from", "from", range.from()).add("a.first_ts < :to", "to", range.to());
    }
}
