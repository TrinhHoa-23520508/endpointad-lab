package com.endpointad.api.user;

import com.endpointad.api.auth.JwtService;
import com.endpointad.api.auth.LoginAttemptPolicy;
import java.time.Instant;

/** Dòng app_user (nội bộ; không bao giờ trả password_hash ra ngoài). */
public record UserAccount(long id, String username, String passwordHash, String role, boolean enabled,
                          LoginAttemptPolicy.AttemptState attempts, Instant createdAt) {

    public JwtService.AuthenticatedUser toAuthenticated() {
        return new JwtService.AuthenticatedUser(id, username, role);
    }

    public UserView toView(Instant now) {
        return new UserView(id, username, role, enabled, attempts.isLockedAt(now), attempts.lockedUntil(), createdAt);
    }

    /** DTO GET /admin/users. */
    public record UserView(long id, String username, String role, boolean enabled, boolean locked,
                           Instant lockedUntil, Instant createdAt) {}
}
