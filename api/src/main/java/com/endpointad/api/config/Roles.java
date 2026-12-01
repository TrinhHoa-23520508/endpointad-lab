package com.endpointad.api.config;

/** Biểu thức @PreAuthorize theo Bảng 72 (VIEWER+ / ANALYST+ / ADMIN). */
public final class Roles {

    public static final String VIEWER_PLUS = "hasAnyRole('VIEWER','ANALYST','ADMIN')";
    public static final String ANALYST_PLUS = "hasAnyRole('ANALYST','ADMIN')";
    public static final String ADMIN = "hasRole('ADMIN')";

    private Roles() {
    }
}
