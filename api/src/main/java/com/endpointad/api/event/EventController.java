package com.endpointad.api.event;

import com.endpointad.api.config.Roles;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** /api/v1/events (FR-ALT-002, VIEWER+). */
@RestController
@RequestMapping("/api/v1/events")
@PreAuthorize(Roles.VIEWER_PLUS)
public class EventController {

    private final EventQueryService events;

    public EventController(EventQueryService events) {
        this.events = events;
    }

    @GetMapping("/{uid}")
    public EventQueryService.EventDetail get(@PathVariable String uid) {
        return events.detail(uid);
    }

    @GetMapping("/{uid}/context")
    public EventQueryService.EventContext context(@PathVariable String uid) {
        return events.context(uid);
    }
}
