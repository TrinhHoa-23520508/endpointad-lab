package com.endpointad.api.settings;

import com.endpointad.api.config.Roles;
import java.security.Principal;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/settings")
public class SettingsController {

    private final SettingsService settings;

    public SettingsController(SettingsService settings) {
        this.settings = settings;
    }

    @GetMapping
    @PreAuthorize(Roles.VIEWER_PLUS)
    public AppSettings get() {
        return settings.current();
    }

    @PutMapping
    @PreAuthorize(Roles.ADMIN)
    public AppSettings put(@RequestBody SettingsUpdate update, Principal principal) {
        return settings.update(update, principal.getName());
    }
}
