package com.endpointad.api.realtime;

import com.endpointad.api.realtime.RealtimePublisher.ScoredEvent;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

/** Bộ đệm sự kiện cho /topic/events: gom lại và xả theo nhịp cố định (FR-ING-006, ≤ 4 lần/giây). */
public class EventBatchBuffer {

    private final int maxBatchSize;
    private final int maxBuffered;
    private final Deque<ScoredEvent> pending = new ArrayDeque<>();

    public EventBatchBuffer(int maxBatchSize, int maxBuffered) {
        this.maxBatchSize = maxBatchSize;
        this.maxBuffered = maxBuffered;
    }

    public synchronized void add(List<ScoredEvent> events) {
        for (ScoredEvent event : events) {
            if (pending.size() >= maxBuffered) {
                pending.pollFirst();
            }
            pending.addLast(event);
        }
    }

    public synchronized List<ScoredEvent> drain() {
        List<ScoredEvent> batch = new ArrayList<>(Math.min(pending.size(), maxBatchSize));
        while (!pending.isEmpty() && batch.size() < maxBatchSize) {
            batch.add(pending.pollFirst());
        }
        return batch;
    }

    public synchronized int size() {
        return pending.size();
    }
}
