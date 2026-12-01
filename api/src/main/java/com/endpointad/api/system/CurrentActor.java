package com.endpointad.api.system;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

/** Người dùng hiện tại (username + có phải ADMIN) cho kiểm tra quyền sở hữu phiên/job. */
public record CurrentActor(String username, boolean admin) {

    public static CurrentActor current() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        boolean admin = auth.getAuthorities().stream().anyMatch(a -> "ROLE_ADMIN".equals(a.getAuthority()));
        return new CurrentActor(auth.getName(), admin);
    }

    public boolean canAccess(String owner) {
        return admin || username.equals(owner);
    }
}
