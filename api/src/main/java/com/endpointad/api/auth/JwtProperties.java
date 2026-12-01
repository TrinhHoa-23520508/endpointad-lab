package com.endpointad.api.auth;

import java.nio.charset.StandardCharsets;
import org.springframework.boot.context.properties.ConfigurationProperties;

/** endpointad.jwt.* – JWT HS256 60 phút, refresh 24 giờ (FR-AUT-001). */
@ConfigurationProperties("endpointad.jwt")
public record JwtProperties(String secret, int accessTtlMinutes, int refreshTtlHours, boolean cookieSecure) {

    private static final int MIN_SECRET_BYTES = 32;

    public JwtProperties {
        if (secret == null || secret.getBytes(StandardCharsets.UTF_8).length < MIN_SECRET_BYTES) {
            throw new IllegalStateException("JWT_SECRET phải dài ít nhất 32 byte");
        }
    }
}
