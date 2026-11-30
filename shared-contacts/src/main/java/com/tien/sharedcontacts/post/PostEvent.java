package com.tien.sharedcontacts.post;

import java.time.Instant;

/** Shared Kafka contract; both producer and consumer resolve the same type header. */
public record PostEvent(String postId, String userId, String eventType, Instant timestamp) {}
