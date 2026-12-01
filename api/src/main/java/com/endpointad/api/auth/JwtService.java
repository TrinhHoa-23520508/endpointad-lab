package com.endpointad.api.auth;

import java.util.Optional;

/**
 * Hợp đồng giữa package auth (api-core cài đặt) và realtime (STOMP CONNECT dùng để xác thực).
 * parseAccessToken trả rỗng nếu token sai/hết hạn.
 */
public interface JwtService {

    record AuthenticatedUser(long id, String username, String role) {}

    String issueAccessToken(AuthenticatedUser user);

    Optional<AuthenticatedUser> parseAccessToken(String token);
}
