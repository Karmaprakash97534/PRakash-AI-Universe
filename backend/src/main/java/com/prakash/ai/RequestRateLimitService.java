package com.prakash.ai;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Service;

/**
 * Process-local fixed-window limiter. Use a shared store (for example Redis)
 * before running multiple backend instances.
 */
@Service
public class RequestRateLimitService {
  private static final int MAX_KEYS = 20000;
  private final ConcurrentHashMap<String, Window> windows = new ConcurrentHashMap<>();

  public boolean allow(String key, int limit, long windowMillis) {
    if (key == null || key.isBlank() || limit < 1 || windowMillis < 1) return false;
    long now = System.currentTimeMillis();
    windows.entrySet().removeIf(entry -> now - entry.getValue().startedAt() >= windowMillis);
    if (!windows.containsKey(key) && windows.size() >= MAX_KEYS) return false;
    AtomicBoolean allowed = new AtomicBoolean(false);
    windows.compute(key, (ignored, current) -> {
      Window window = current;
      if (window == null || now - window.startedAt() >= windowMillis) {
        window = new Window(now, 0);
      }
      if (window.count() < limit) {
        allowed.set(true);
        return new Window(window.startedAt(), window.count() + 1);
      }
      return window;
    });
    if (windows.size() > MAX_KEYS) {
      windows.entrySet().removeIf(entry -> now - entry.getValue().startedAt() >= windowMillis);
    }
    return allowed.get();
  }

  private record Window(long startedAt, int count) {}
}
