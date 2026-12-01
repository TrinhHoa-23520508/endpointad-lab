package com.endpointad.api.alertengine;

import com.endpointad.api.alert.AlertSummary;
import com.endpointad.api.realtime.RealtimePublisher;
import com.endpointad.api.realtime.RealtimePublisher.AlertChange;
import com.endpointad.api.settings.AppSettings;
import com.endpointad.api.settings.SettingsService;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Supplier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/**
 * Ghi cảnh báo cho luồng trực tiếp (FR-ING-005): gom bất thường theo (scenario, phiên phát lại, host), mở rộng
 * cảnh báo NEW/ACKNOWLEDGED còn trong khoảng gom hoặc tạo cảnh báo mới, liên kết sự kiện, phát /topic/alerts
 * sau commit.
 */
@Service
public class AlertWriter {

    public record Change(AlertChange type, AlertSummary alert) {}

    private final LiveAlertRepository alerts;
    private final SettingsService settings;
    private final RealtimePublisher publisher;
    private final Supplier<UUID> idGenerator;

    public AlertWriter(LiveAlertRepository alerts, SettingsService settings, RealtimePublisher publisher) {
        this.alerts = alerts;
        this.settings = settings;
        this.publisher = publisher;
        this.idGenerator = UUID::randomUUID;
    }

    @Transactional
    public List<Change> write(List<LiveAnomaly> anomalies) {
        if (anomalies.isEmpty()) {
            return List.of();
        }
        AppSettings current = settings.current();
        List<Change> changes = new ArrayList<>();
        for (List<LiveAnomaly> sameKey : byKey(anomalies).values()) {
            Map<String, LiveAnomaly> contextByUid = new LinkedHashMap<>();
            sameKey.forEach(a -> contextByUid.put(a.anomaly().eventUid(), a));
            List<AlertGrouper.Anomaly> plain = sameKey.stream().map(LiveAnomaly::anomaly).toList();
            for (AlertGrouper.Group group : AlertGrouper.group(plain, current.groupingWindow())) {
                LiveAnomaly context = contextByUid.get(group.maxMember().eventUid());
                changes.add(apply(group, context, current));
            }
        }
        publishAfterCommit(changes);
        return changes;
    }

    private Change apply(AlertGrouper.Group group, LiveAnomaly context, AppSettings current) {
        Duration window = current.groupingWindow();
        List<String> uids = group.members().stream().map(AlertGrouper.Anomaly::eventUid).toList();
        Optional<AlertState> open = alerts.findLatestOpen(context.scenario(), group.hostId(),
                context.replaySessionId());
        if (open.isPresent() && AlertGrouper.withinWindow(open.get().lastTs(), group.firstTs(), window)) {
            int added = alerts.link(open.get().id(), uids);
            AlertState extended = open.get().extend(group, added, context, current.boundaries());
            alerts.update(extended);
            return new Change(AlertChange.UPDATED, extended.toSummary());
        }
        AlertState created = AlertState.create(idGenerator.get(), group, context, current.boundaries());
        alerts.insert(created);
        alerts.link(created.id(), uids);
        return new Change(AlertChange.CREATED, created.toSummary());
    }

    private static Map<LiveAnomaly.GroupKey, List<LiveAnomaly>> byKey(List<LiveAnomaly> anomalies) {
        Map<LiveAnomaly.GroupKey, List<LiveAnomaly>> result = new LinkedHashMap<>();
        anomalies.forEach(a -> result.computeIfAbsent(a.key(), k -> new ArrayList<>()).add(a));
        return result;
    }

    private void publishAfterCommit(List<Change> changes) {
        Runnable publish = () -> changes.forEach(c -> publisher.publishAlert(c.type(), c.alert()));
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    publish.run();
                }
            });
        } else {
            publish.run();
        }
    }
}
