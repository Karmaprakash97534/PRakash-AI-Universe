package com.prakash.ai;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RequestRateLimitServiceTest {
  @Test
  void allowsRequestsUpToConfiguredLimit() {
    RequestRateLimitService limiter = new RequestRateLimitService();
    assertTrue(limiter.allow("chat:127.0.0.1", 2, 60_000));
    assertTrue(limiter.allow("chat:127.0.0.1", 2, 60_000));
    assertFalse(limiter.allow("chat:127.0.0.1", 2, 60_000));
  }

  @Test
  void tracksDifferentKeysIndependently() {
    RequestRateLimitService limiter = new RequestRateLimitService();
    assertTrue(limiter.allow("chat:127.0.0.1", 1, 60_000));
    assertTrue(limiter.allow("chat:127.0.0.2", 1, 60_000));
  }

  @Test
  void rejectsInvalidLimitConfiguration() {
    RequestRateLimitService limiter = new RequestRateLimitService();
    assertFalse(limiter.allow("chat:127.0.0.1", 0, 60_000));
    assertFalse(limiter.allow("chat:127.0.0.1", 1, 0));
  }
}
