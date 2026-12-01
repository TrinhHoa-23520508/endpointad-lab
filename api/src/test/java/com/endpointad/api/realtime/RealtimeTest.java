package com.endpointad.api.realtime;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.endpointad.api.auth.JwtService;
import com.endpointad.api.realtime.RealtimePublisher.ScoredEvent;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.MessageBuilder;

class RealtimeTest {

    private static ScoredEvent event(int i) {
        return new ScoredEvent("e" + i, Instant.EPOCH, "h", "LIVE", 0.5, false, "ONLINE", "SCORED");
    }

    @Test
    void manyPublishCallsBetweenFlushesBecomeOneMessage() {
        SimpMessagingTemplate template = mock(SimpMessagingTemplate.class);
        RealtimePublisherImpl publisher = new RealtimePublisherImpl(template);
        for (int i = 0; i < 50; i++) {
            publisher.publishEvents(List.of(event(i)));
        }
        publisher.flushEvents();
        publisher.flushEvents();

        ArgumentCaptor<Object> payload = ArgumentCaptor.forClass(Object.class);
        verify(template, times(1)).convertAndSend(eq("/topic/events"), payload.capture());
        assertThat(((RealtimePublisherImpl.EventsMessage) payload.getValue()).batch()).hasSize(50);
        assertThat(1000 / RealtimePublisherImpl.FLUSH_INTERVAL_MS).isLessThanOrEqualTo(4);
    }

    @Test
    void bufferDropsOldestBeyondCapacityAndCapsBatch() {
        EventBatchBuffer buffer = new EventBatchBuffer(3, 5);
        List<ScoredEvent> events = new ArrayList<>();
        for (int i = 0; i < 7; i++) {
            events.add(event(i));
        }
        buffer.add(events);
        assertThat(buffer.drain()).extracting(ScoredEvent::eventUid).containsExactly("e2", "e3", "e4");
        assertThat(buffer.size()).isEqualTo(2);
    }

    @Test
    void stompConnectRequiresValidBearerToken() {
        JwtService jwt = mock(JwtService.class);
        when(jwt.parseAccessToken("good")).thenReturn(Optional.of(new JwtService.AuthenticatedUser(1, "a", "ANALYST")));
        when(jwt.parseAccessToken("bad")).thenReturn(Optional.empty());
        StompAuthInterceptor interceptor = new StompAuthInterceptor(jwt);

        Message<?> ok = interceptor.preSend(connect("Bearer good"), null);
        assertThat(StompHeaderAccessor.wrap(ok).getUser().getName()).isEqualTo("a");
        assertThatThrownBy(() -> interceptor.preSend(connect("Bearer bad"), null))
                .isInstanceOf(MessageDeliveryException.class);
        assertThatThrownBy(() -> interceptor.preSend(connect(null), null))
                .isInstanceOf(MessageDeliveryException.class);
    }

    @Test
    void subscribeWithoutAuthenticatedUserIsRejected() {
        StompAuthInterceptor interceptor = new StompAuthInterceptor(mock(JwtService.class));
        StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.SUBSCRIBE);
        accessor.setDestination("/topic/alerts");
        accessor.setLeaveMutable(true);
        Message<byte[]> message = MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
        assertThatThrownBy(() -> interceptor.preSend(message, null)).isInstanceOf(MessageDeliveryException.class);
    }

    private static Message<byte[]> connect(String authorization) {
        StompHeaderAccessor accessor = StompHeaderAccessor.create(StompCommand.CONNECT);
        if (authorization != null) {
            accessor.addNativeHeader("Authorization", authorization);
        }
        accessor.setLeaveMutable(true);
        return MessageBuilder.createMessage(new byte[0], accessor.getMessageHeaders());
    }
}
