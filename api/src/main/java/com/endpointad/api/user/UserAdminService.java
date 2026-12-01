package com.endpointad.api.user;

import com.endpointad.api.auth.LoginAttemptPolicy;
import com.endpointad.api.auth.RefreshTokenStore;
import com.endpointad.api.common.ApiException;
import com.endpointad.api.common.AuditService;
import com.endpointad.api.common.ErrorCode;
import java.time.Clock;
import java.util.List;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Quản lý tài khoản (FR-AUT-004): tạo, gán vai trò, khóa/mở, đặt lại mật khẩu; có audit. */
@Service
public class UserAdminService {

    /** Body POST /admin/users. */
    public record CreateUser(String username, String password, String role) {}

    /** Body PATCH /admin/users/{id}. */
    public record PatchUser(String role, Boolean enabled, String password, Boolean unlock) {}

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final RefreshTokenStore refreshTokens;
    private final AuditService audit;
    private final Clock clock;

    public UserAdminService(UserRepository users, PasswordEncoder encoder, RefreshTokenStore refreshTokens,
                            AuditService audit, Clock clock) {
        this.users = users;
        this.encoder = encoder;
        this.refreshTokens = refreshTokens;
        this.audit = audit;
        this.clock = clock;
    }

    public List<UserAccount.UserView> list() {
        return users.findAll().stream().map(u -> u.toView(clock.instant())).toList();
    }

    @Transactional
    public UserAccount.UserView create(CreateUser request, String actor) {
        if (!CredentialRules.isValidUsername(request.username())) {
            throw ApiException.invalid("username", "3-32 chars [a-z0-9._-]");
        }
        requireValidPassword(request.password());
        requireValidRole(request.role());
        if (users.findByUsername(request.username()).isPresent()) {
            throw ApiException.invalid("username", "duplicate");
        }
        long id = users.insert(request.username(), encoder.encode(request.password()), request.role());
        UserAccount.UserView created = view(id);
        audit.record(actor, "USER_CREATE", "user:" + id, null, created);
        return created;
    }

    @Transactional
    public UserAccount.UserView patch(long id, PatchUser request, String actor) {
        UserAccount target = users.findById(id).orElseThrow(() -> ApiException.notFound("tài khoản"));
        UserAccount.UserView before = target.toView(clock.instant());
        guardAdminRemoval(target, request, actor);
        applyPatch(target, request);
        UserAccount.UserView after = view(id);
        audit.record(actor, "USER_UPDATE", "user:" + id, before, after);
        return after;
    }

    private void applyPatch(UserAccount target, PatchUser request) {
        if (request.role() != null) {
            requireValidRole(request.role());
            users.updateRole(target.id(), request.role());
        }
        if (request.password() != null) {
            requireValidPassword(request.password());
            users.updatePassword(target.id(), encoder.encode(request.password()));
            refreshTokens.revokeAllForUser(target.id());
        }
        if (request.enabled() != null) {
            users.updateEnabled(target.id(), request.enabled());
            if (!request.enabled()) {
                refreshTokens.revokeAllForUser(target.id());
            }
        }
        if (Boolean.TRUE.equals(request.unlock())) {
            users.saveAttempts(target.id(), LoginAttemptPolicy.AttemptState.CLEAN);
        }
    }

    private void guardAdminRemoval(UserAccount target, PatchUser request, String actor) {
        boolean disabling = Boolean.FALSE.equals(request.enabled());
        boolean demoting = request.role() != null && !"ADMIN".equals(request.role());
        if (disabling && target.username().equals(actor)) {
            throw new ApiException(ErrorCode.ACCESS_DENIED, "Không thể tự khóa tài khoản của mình");
        }
        boolean removesAdmin = "ADMIN".equals(target.role()) && target.enabled() && (disabling || demoting);
        if (removesAdmin && users.countEnabledAdmins() <= 1) {
            throw new ApiException(ErrorCode.ACCESS_DENIED, "Không thể khóa/hạ quyền ADMIN cuối cùng");
        }
    }

    private UserAccount.UserView view(long id) {
        return users.findById(id).orElseThrow(() -> ApiException.notFound("tài khoản")).toView(clock.instant());
    }

    private static void requireValidPassword(String password) {
        if (!CredentialRules.isValidPassword(password)) {
            throw ApiException.invalid("password", "10-128 chars with letters and digits");
        }
    }

    private static void requireValidRole(String role) {
        if (!CredentialRules.isValidRole(role)) {
            throw ApiException.invalid("role", "ADMIN|ANALYST|VIEWER");
        }
    }
}
