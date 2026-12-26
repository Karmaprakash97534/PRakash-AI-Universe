package com.prakash.ai;

import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import org.springframework.stereotype.Service;

/**
 * Process-local fixed-window limiter. Use a shared store (for example Redis)
 * before running multiple backend instances.
 */
@Service
public class RequestRateLimitService {
  private static final int MAX_KEYS = 20000;
  private static final long CLEANUP_INTERVAL_MILLIS = 30000;
  private final Map<String, Window> windows = new HashMap<>();
  private long lastCleanupAt;

  public synchronized boolean allow(String key, int limit, long windowMillis) {
    if (key == null || key.isBlank() || limit < 1 || windowMillis < 1) return false;
    long now = System.currentTimeMillis();
    cleanupExpired(now);

    Window current = windows.get(key);
    if (current == null || now >= current.expiresAt()) {
      if (current == null && windows.size() >= MAX_KEYS) return false;
      windows.put(key, new Window(now, now + windowMillis, 1));
      return true;
    }
    if (current.count() >= limit) return false;
    windows.put(key, new Window(current.startedAt(), current.expiresAt(), current.count() + 1));
    return true;
  }

  private void cleanupExpired(long now) {
    if (now - lastCleanupAt < CLEANUP_INTERVAL_MILLIS) return;
    lastCleanupAt = now;
    Iterator<Map.Entry<String, Window>> iterator = windows.entrySet().iterator();
    while (iterator.hasNext()) {
      if (now >= iterator.next().getValue().expiresAt()) iterator.remove();
    }
  }

  private record Window(long startedAt, long expiresAt, int count) {}
}
