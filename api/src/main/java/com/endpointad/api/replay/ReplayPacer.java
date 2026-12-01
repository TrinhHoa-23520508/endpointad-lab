package com.endpointad.api.replay;

import java.time.Instant;
import java.util.List;

/**
 * Nhịp phát lại (FR-RPL-001): thời gian mô phỏng tiến elapsed × speed; phát mọi sự kiện có ts ≤ simTime.
 * Dữ liệu thưa: đảm bảo tối thiểu speed sự kiện/giây (100× ≥ 100 sự kiện/giây, NFR-PERF-003) bằng cách nhảy
 * simTime tới sự kiện kế tiếp thay vì chờ khoảng trống.
 */
public final class ReplayPacer {

    public static final int MAX_EVENTS_PER_TICK = 1000;

    public record Position(int cursor, Instant simTime, double credit) {}

    public record Step(Position next, int from, int to) {

        public int count() {
            return to - from;
        }
    }

    private ReplayPacer() {
    }

    public static Step advance(List<Instant> timeline, Position position, long elapsedMs, int speed) {
        int start = position.cursor();
        Instant simTime = position.simTime().plusMillis(elapsedMs * speed);
        double credit = Math.min(position.credit() + elapsedMs * speed / 1000.0, speed * 2.0 + 1);
        int end = start;
        while (end < timeline.size() && end - start < MAX_EVENTS_PER_TICK && !timeline.get(end).isAfter(simTime)) {
            end++;
        }
        int minimum = (int) Math.floor(credit);
        while (end - start < minimum && end < timeline.size() && end - start < MAX_EVENTS_PER_TICK) {
            end++;
        }
        if (end > start && timeline.get(end - 1).isAfter(simTime)) {
            simTime = timeline.get(end - 1);
        }
        double remaining = Math.max(0, credit - (end - start));
        return new Step(new Position(end, simTime, remaining), start, end);
    }

    /** Seek theo phần trăm → chỉ số sự kiện gần nhất (Seek 50% → sự kiện gần nhất). */
    public static int seekIndex(int total, double seekPercent) {
        if (total == 0) {
            return 0;
        }
        int index = (int) Math.round(total * seekPercent / 100.0);
        return Math.max(0, Math.min(total - 1, index));
    }
}
