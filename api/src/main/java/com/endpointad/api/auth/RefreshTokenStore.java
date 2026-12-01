package com.endpointad.api.auth;

import com.endpointad.api.common.Hashing;
import java.security.SecureRandom;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Refresh token ngẫu nhiên; DB chỉ lưu SHA-256 (FR-AUT-002). */
@Repository
public class RefreshTokenStore {

    private static final int TOKEN_BYTES = 32;

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final Duration ttl;
    private final SecureRandom random = new SecureRandom();

    public RefreshTokenStore(JdbcTemplate jdbc, Clock clock, JwtProperties properties) {
        this.jdbc = jdbc;
        this.clock = clock;
        this.ttl = Duration.ofHours(properties.refreshTtlHours());
    }

    public Duration ttl() {
        return ttl;
    }

    public String issue(long userId) {
        byte[] bytes = new byte[TOKEN_BYTES];
        random.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        Instant now = clock.instant();
        jdbc.update("INSERT INTO refresh_token (user_id, token_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
                userId, Hashing.sha256Hex(token), Timestamp.from(now.plus(ttl)), Timestamp.from(now));
        return token;
    }

    /** User id nếu token còn hiệu lực (chưa thu hồi, chưa hết hạn). */
    public Optional<Long> findActiveUserId(String token) {
        if (token == null || token.isBlank()) {
            return Optional.empty();
        }
        return jdbc.query("SELECT user_id FROM refresh_token WHERE token_hash = ? AND revoked_at IS NULL "
                        + "AND expires_at > ?", (rs, i) -> rs.getLong(1),
                Hashing.sha256Hex(token), Timestamp.from(clock.instant())).stream().findFirst();
    }

    public void revoke(String token) {
        if (token == null || token.isBlank()) {
            return;
        }
        jdbc.update("UPDATE refresh_token SET revoked_at = ? WHERE token_hash = ? AND revoked_at IS NULL",
                Timestamp.from(clock.instant()), Hashing.sha256Hex(token));
    }

    public void revokeAllForUser(long userId) {
        jdbc.update("UPDATE refresh_token SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                Timestamp.from(clock.instant()), userId);
    }
}
