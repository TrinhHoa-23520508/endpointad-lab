package com.endpointad.api.auth;

import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.ErrorCode;
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** /api/v1/auth/* (FR-AUT-001, FR-AUT-002). */
@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {

    static final String REFRESH_COOKIE = "refresh_token";
    private static final String COOKIE_PATH = "/api/v1/auth";

    /** Body POST /auth/login. */
    public record LoginRequest(String username, String password) {}

    /** Body trả về khi cấp token. */
    public record TokenResponse(String accessToken, long expiresIn, UserDto user) {}

    /** {id, username, role}. */
    public record UserDto(long id, String username, String role) {

        static UserDto of(JwtService.AuthenticatedUser user) {
            return new UserDto(user.id(), user.username(), user.role());
        }
    }

    private final AuthService auth;
    private final RefreshTokenStore refreshTokens;
    private final JwtProperties properties;

    public AuthController(AuthService auth, RefreshTokenStore refreshTokens, JwtProperties properties) {
        this.auth = auth;
        this.refreshTokens = refreshTokens;
        this.properties = properties;
    }

    @PostMapping("/login")
    public ResponseEntity<TokenResponse> login(@RequestBody LoginRequest request) {
        return withCookie(auth.login(request.username(), request.password()));
    }

    @PostMapping("/refresh")
    public ResponseEntity<TokenResponse> refresh(
            @CookieValue(name = REFRESH_COOKIE, required = false) String refreshToken) {
        return withCookie(auth.refresh(refreshToken));
    }

    @PostMapping("/logout")
    public ResponseEntity<Void> logout(@CookieValue(name = REFRESH_COOKIE, required = false) String refreshToken) {
        auth.logout(refreshToken);
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, cookie("", Duration.ZERO)).build();
    }

    @GetMapping("/me")
    public UserDto me(Authentication authentication) {
        if (authentication == null || !(authentication.getDetails() instanceof JwtService.AuthenticatedUser user)) {
            throw new ApiException(ErrorCode.AUTH_TOKEN_EXPIRED);
        }
        return UserDto.of(user);
    }

    private ResponseEntity<TokenResponse> withCookie(AuthService.TokenGrant grant) {
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, cookie(grant.refreshToken(), refreshTokens.ttl()))
                .body(new TokenResponse(grant.accessToken(), grant.expiresIn(), UserDto.of(grant.user())));
    }

    private String cookie(String value, Duration maxAge) {
        return ResponseCookie.from(REFRESH_COOKIE, value).httpOnly(true).secure(properties.cookieSecure())
                .sameSite("Strict").path(COOKIE_PATH).maxAge(maxAge).build().toString();
    }
}
