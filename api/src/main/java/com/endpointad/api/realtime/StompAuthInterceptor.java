package com.endpointad.api.realtime;

import com.endpointad.api.auth.JwtService;
import java.util.List;
import java.util.Optional;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.MessageDeliveryException;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.stereotype.Component;

/** Xác thực khung STOMP CONNECT bằng access token; SUBSCRIBE/SEND khi chưa xác thực bị từ chối. */
@Component
public class StompAuthInterceptor implements ChannelInterceptor {

    private static final String BEARER = "Bearer ";

    private final JwtService jwtService;

    public StompAuthInterceptor(JwtService jwtService) {
        this.jwtService = jwtService;
    }

    @Override
    public Message<?> preSend(Message<?> message, MessageChannel channel) {
        StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);
        if (accessor == null) {
            return message;
        }
        if (StompCommand.CONNECT.equals(accessor.getCommand())) {
            JwtService.AuthenticatedUser user = authenticate(accessor.getFirstNativeHeader("Authorization"))
                    .orElseThrow(() -> new MessageDeliveryException("AUTH_INVALID_CREDENTIALS"));
            accessor.setUser(new UsernamePasswordAuthenticationToken(user.username(), null,
                    List.of(new SimpleGrantedAuthority("ROLE_" + user.role()))));
        } else if (requiresUser(accessor.getCommand()) && accessor.getUser() == null) {
            throw new MessageDeliveryException("AUTH_INVALID_CREDENTIALS");
        }
        return message;
    }

    private static boolean requiresUser(StompCommand command) {
        return StompCommand.SUBSCRIBE.equals(command) || StompCommand.SEND.equals(command);
    }

    private Optional<JwtService.AuthenticatedUser> authenticate(String header) {
        if (header == null || !header.startsWith(BEARER)) {
            return Optional.empty();
        }
        return jwtService.parseAccessToken(header.substring(BEARER.length()).trim());
    }
}
