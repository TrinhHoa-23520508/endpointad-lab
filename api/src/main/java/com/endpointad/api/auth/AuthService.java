package com.endpointad.api.auth;

import com.endpointad.api.auth.LoginAttemptPolicy.AttemptState;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.AuditService;
import com.endpointad.api.common.ErrorCode;
import com.endpointad.api.user.UserAccount;
import com.endpointad.api.user.UserRepository;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

/** Đăng nhập, làm mới, đăng xuất (FR-AUT-001, FR-AUT-002). Không giao dịch bao ngoài để bộ đếm sai luôn được lưu. */
@Service
public class AuthService {

    /** Kết quả cấp token: access token cho body, refresh token cho cookie. */
    public record TokenGrant(String accessToken, long expiresIn, JwtService.AuthenticatedUser user,
                             String refreshToken) {}

    private final UserRepository users;
    private final RefreshTokenStore refreshTokens;
    private final JwtServiceImpl jwt;
    private final PasswordEncoder encoder;
    private final AuditService audit;
    private final Clock clock;
    private final String dummyHash;

    public AuthService(UserRepository users, RefreshTokenStore refreshTokens, JwtServiceImpl jwt,
                       PasswordEncoder encoder, AuditService audit, Clock clock) {
        this.users = users;
        this.refreshTokens = refreshTokens;
        this.jwt = jwt;
        this.encoder = encoder;
        this.audit = audit;
        this.clock = clock;
        this.dummyHash = encoder.encode("timing-equalizer-0");
    }

    public TokenGrant login(String username, String password) {
        Instant now = clock.instant();
        UserAccount account = users.findByUsername(username == null ? "" : username).orElse(null);
        if (account == null) {
            encoder.matches(password == null ? "" : password, dummyHash);
            throw invalidCredentials(username);
        }
        if (account.attempts().isLockedAt(now)) {
            audit.record(username, "LOGIN_FAILED", "user:" + account.id(), null, Map.of("reason", "LOCKED"));
            throw locked(account.attempts(), now);
        }
        if (password == null || !encoder.matches(password, account.passwordHash()) || !account.enabled()) {
            throw registerFailure(account, now);
        }
        users.saveAttempts(account.id(), AttemptState.CLEAN);
        audit.record(username, "LOGIN_SUCCESS", "user:" + account.id(), null, null);
        return grant(account);
    }

    public TokenGrant refresh(String refreshToken) {
        long userId = refreshTokens.findActiveUserId(refreshToken)
                .orElseThrow(() -> new ApiException(ErrorCode.AUTH_TOKEN_EXPIRED));
        UserAccount account = users.findById(userId).filter(UserAccount::enabled)
                .orElseThrow(() -> new ApiException(ErrorCode.AUTH_TOKEN_EXPIRED));
        refreshTokens.revoke(refreshToken);
        return grant(account);
    }

    public void logout(String refreshToken) {
        refreshTokens.revoke(refreshToken);
    }

    private TokenGrant grant(UserAccount account) {
        JwtService.AuthenticatedUser user = account.toAuthenticated();
        return new TokenGrant(jwt.issueAccessToken(user), jwt.accessTtlSeconds(), user,
                refreshTokens.issue(account.id()));
    }

    private ApiException registerFailure(UserAccount account, Instant now) {
        AttemptState next = LoginAttemptPolicy.afterFailure(account.attempts(), now);
        users.saveAttempts(account.id(), next);
        audit.record(account.username(), "LOGIN_FAILED", "user:" + account.id(), null, null);
        if (next.isLockedAt(now)) {
            audit.record(account.username(), "ACCOUNT_LOCKED", "user:" + account.id(), null,
                    Map.of("lockedUntil", next.lockedUntil().toString()));
            return locked(next, now);
        }
        return invalidCredentials(null);
    }

    private ApiException invalidCredentials(String unknownUsername) {
        if (unknownUsername != null) {
            audit.record(unknownUsername.length() > 64 ? unknownUsername.substring(0, 64) : unknownUsername,
                    "LOGIN_FAILED", null, null, Map.of("reason", "UNKNOWN_USER"));
        }
        return new ApiException(ErrorCode.AUTH_INVALID_CREDENTIALS);
    }

    private static ApiException locked(AttemptState state, Instant now) {
        return new ApiException(ErrorCode.AUTH_LOCKED, ErrorCode.AUTH_LOCKED.defaultMessage(), List.of(),
                (int) LoginAttemptPolicy.retryAfterSeconds(state, now));
    }
}
