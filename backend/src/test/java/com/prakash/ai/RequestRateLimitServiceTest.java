package com.prakash.ai;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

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
