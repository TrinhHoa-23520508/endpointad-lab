package com.endpointad.api.upload;

import com.endpointad.api.realtime.RealtimePublisher;
import com.endpointad.api.scoring.EndpointEvent;
import com.endpointad.api.scoring.EventScoringPipeline;
import com.endpointad.api.scoring.EventStore;
import com.endpointad.api.scoring.EventUids;
import com.endpointad.api.scoring.ScoringService.ScoringMode;
import jakarta.annotation.PreDestroy;
import java.io.IOException;
import java.io.Reader;
import java.nio.file.Path;
import java.time.Clock;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/**
 * Worker hàng đợi đơn (FR-UPL-002): tối đa 1 job RUNNING; chấm theo lô 500 qua EventScoringPipeline; tiến độ
 * /topic/uploads/{id} ≤ mỗi 1 giây; ML lỗi 3 lô liên tiếp → FAILED, giữ phần đã chấm.
 */
@Component
public class UploadWorker {

    public static final int BATCH_SIZE = 500;
    public static final int MAX_CONSECUTIVE_ML_FAILURES = 3;
    static final long PROGRESS_INTERVAL_MS = 1000;
    private static final Logger log = LoggerFactory.getLogger(UploadWorker.class);

    private final UploadJobRepository jobs;
    private final EventStore store;
    private final EventScoringPipeline pipeline;
    private final RealtimePublisher publisher;
    private final Clock clock;
    private final AtomicBoolean busy = new AtomicBoolean(false);
    private final ExecutorService executor = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "upload-worker");
        t.setDaemon(true);
        return t;
    });

    public UploadWorker(UploadJobRepository jobs, EventStore store, EventScoringPipeline pipeline,
                        RealtimePublisher publisher, Clock clock) {
        this.jobs = jobs;
        this.store = store;
        this.pipeline = pipeline;
        this.publisher = publisher;
        this.clock = clock;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void failInterruptedJobs() {
        jobs.failInterrupted(clock.instant());
    }

    @Scheduled(fixedDelay = 1000, initialDelay = 2000)
    public void poll() {
        if (!busy.compareAndSet(false, true)) {
            return;
        }
        Optional<UploadJob> next = jobs.oldestQueued();
        if (next.isEmpty()) {
            busy.set(false);
            return;
        }
        executor.submit(() -> {
            try {
                run(next.get());
            } finally {
                busy.set(false);
            }
        });
    }

    void run(UploadJob queued) {
        UploadJob job = withState(queued, queued.state().transitionTo(UploadJobState.RUNNING), 0, null);
        jobs.update(job);
        publish(job);
        Progress progress = new Progress(job);
        try (Reader reader = UploadService.openStrictUtf8(Path.of(job.stagedPath()))) {
            List<EndpointEvent> batch = new ArrayList<>(BATCH_SIZE);
            UploadCsvScanner.scan(reader, job.track(), job.createdAt(), (row, event) -> {
                batch.add(event.withUid(EventUids.upload(job.id(), row))
                        .withContext(job.scenario(), job.track(), null, null, job.id()));
                if (batch.size() >= BATCH_SIZE) {
                    flush(batch, progress);
                }
            });
            if (!progress.failed) {
                flush(batch, progress);
            }
            finish(progress, progress.failed ? UploadJobState.FAILED : UploadJobState.COMPLETED,
                    progress.failed ? "ML_SERVICE_UNAVAILABLE: 3 lô liên tiếp lỗi" : null);
        } catch (StopProcessing stop) {
            finish(progress, UploadJobState.FAILED, "ML_SERVICE_UNAVAILABLE: 3 lô liên tiếp lỗi");
        } catch (IOException | RuntimeException e) {
            log.error("Upload job {} failed", job.id(), e);
            finish(progress, UploadJobState.FAILED, "INTERNAL_ERROR");
        }
    }

    private void flush(List<EndpointEvent> batch, Progress progress) {
        if (batch.isEmpty()) {
            return;
        }
        Set<String> inserted = store.insertNew(batch);
        List<EndpointEvent> fresh = batch.stream().filter(e -> inserted.contains(e.eventUid())).toList();
        EventScoringPipeline.Result result = pipeline.process(new EventScoringPipeline.Request(
                progress.job.track(), fresh, ScoringMode.ONLINE_BATCH, true, true));
        progress.consecutiveFailures = result.onlineFailed() ? progress.consecutiveFailures + 1 : 0;
        progress.processed += batch.size();
        batch.clear();
        if (progress.consecutiveFailures >= MAX_CONSECUTIVE_ML_FAILURES) {
            progress.failed = true;
            throw new StopProcessing();
        }
        long now = clock.millis();
        if (now - progress.lastPublishMillis >= PROGRESS_INTERVAL_MS) {
            progress.job = withState(progress.job, UploadJobState.RUNNING, progress.processed, null);
            jobs.update(progress.job);
            publish(progress.job);
            progress.lastPublishMillis = now;
        }
    }

    private void finish(Progress progress, UploadJobState state, String reason) {
        UploadJob done = withState(progress.job, progress.job.state().transitionTo(state), progress.processed, reason);
        UploadJob finished = new UploadJob(done.id(), done.owner(), done.fileName(), done.track(), done.state(),
                done.totalRows(), done.validRows(), done.invalidRows(), done.processedRows(), done.errors(),
                done.unknownColumns(), done.reason(), done.stagedPath(), done.createdAt(), clock.instant());
        jobs.update(finished);
        publish(finished);
    }

    private static UploadJob withState(UploadJob j, UploadJobState state, int processed, String reason) {
        return new UploadJob(j.id(), j.owner(), j.fileName(), j.track(), state, j.totalRows(), j.validRows(),
                j.invalidRows(), processed, j.errors(), j.unknownColumns(), reason != null ? reason : j.reason(),
                j.stagedPath(), j.createdAt(), j.finishedAt());
    }

    private void publish(UploadJob job) {
        publisher.publishToTopic("/topic/uploads/" + job.id(), job.view());
    }

    @PreDestroy
    void shutdown() {
        executor.shutdownNow();
    }

    private static final class Progress {
        private UploadJob job;
        private int processed;
        private int consecutiveFailures;
        private boolean failed;
        private long lastPublishMillis;

        private Progress(UploadJob job) {
            this.job = job;
        }
    }

    private static final class StopProcessing extends RuntimeException {
        private StopProcessing() {
            super(null, null, false, false);
        }
    }
}
