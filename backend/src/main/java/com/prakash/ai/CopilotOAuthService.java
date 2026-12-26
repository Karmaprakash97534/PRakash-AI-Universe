package com.prakash.ai;

import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.HttpMethod;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class CopilotOAuthService {
  private static final long SESSION_TTL_SECONDS = 8 * 60 * 60;
  private static final int MAX_PENDING_STATES = 10000;
  private static final int MAX_SESSIONS = 10000;
  private final SecureRandom random = new SecureRandom();
  private final RestClient http;
  private final Map<String, Long> pendingStates = new ConcurrentHashMap<>();
  private final Map<String, UserToken> sessions = new ConcurrentHashMap<>();

  @Value("${ai.copilot.oauth.client-id:}") private String clientId;
  @Value("${ai.copilot.oauth.client-secret:}") private String clientSecret;
  @Value("${ai.copilot.oauth.redirect-uri:http://localhost:8080/api/copilot/oauth/callback}") private String redirectUri;

  public CopilotOAuthService(RestClient.Builder builder) {
    this.http = builder.build();
  }

  public boolean isConfigured() {
    return clientId != null && !clientId.isBlank() && clientSecret != null && !clientSecret.isBlank();
  }

  public AuthorizationRequest createAuthorizationRequest() {
    if (!isConfigured()) throw new IllegalStateException("GitHub OAuth is not configured. Set GITHUB_OAUTH_CLIENT_ID and GITHUB_OAUTH_CLIENT_SECRET on the backend.");
    byte[] bytes = new byte[32];
    random.nextBytes(bytes);
    String state = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    long now = Instant.now().getEpochSecond();
    pendingStates.entrySet().removeIf(entry -> entry.getValue() <= now);
    sessions.entrySet().removeIf(entry -> entry.getValue().expiresAt() <= now);
    if (pendingStates.size() >= MAX_PENDING_STATES)
      throw new IllegalStateException("Too many pending OAuth attempts. Please try again shortly.");
    pendingStates.put(state, now + 600);
    String authorizationUrl = "https://github.com/login/oauth/authorize?client_id=" + url(clientId)
      + "&redirect_uri=" + url(redirectUri) + "&scope=read%3Auser&state=" + url(state);
    return new AuthorizationRequest(authorizationUrl, state);
  }

  public String exchangeCode(String code, String state, String browserState) {
    if (!constantTimeEquals(state, browserState))
      throw new IllegalArgumentException("OAuth state did not match this browser session. Please restart the connection.");
    Long expires = pendingStates.remove(state);
    if (expires == null || expires <= Instant.now().getEpochSecond())
      throw new IllegalArgumentException("OAuth state is invalid or expired. Please start the connection again.");
    if (code == null || code.isBlank()) throw new IllegalArgumentException("GitHub did not return an authorization code.");
    Map<?, ?> response = http.post().uri("https://github.com/login/oauth/access_token")
      .contentType(MediaType.APPLICATION_JSON).accept(MediaType.APPLICATION_JSON)
      .body(Map.of("client_id", clientId, "client_secret", clientSecret, "code", code, "redirect_uri", redirectUri, "state", state))
      .retrieve().body(Map.class);
    if (response != null && response.get("error") != null)
      throw new IllegalStateException("GitHub rejected the OAuth exchange. Verify the OAuth app configuration and authorization code.");
    if (response == null || response.get("access_token") == null)
      throw new IllegalStateException("GitHub OAuth token exchange failed. Check OAuth app settings and callback URL.");
    String token = String.valueOf(response.get("access_token"));
    if (token.isBlank()) throw new IllegalStateException("GitHub returned an empty access token.");
    byte[] bytes = new byte[32];
    random.nextBytes(bytes);
    String sessionId = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    long now = Instant.now().getEpochSecond();
    sessions.entrySet().removeIf(entry -> entry.getValue().expiresAt() <= now);
    if (sessions.size() >= MAX_SESSIONS)
      throw new IllegalStateException("Too many active Copilot sessions. Please try again later.");
    sessions.put(sessionId, new UserToken(token, now + SESSION_TTL_SECONDS));
    return sessionId;
  }

  public String tokenFor(String sessionId) {
    if (sessionId == null || sessionId.isBlank()) return null;
    UserToken stored = sessions.get(sessionId);
    if (stored == null) return null;
    if (stored.expiresAt() <= Instant.now().getEpochSecond()) {
      sessions.remove(sessionId);
      return null;
    }
    return stored.token();
  }

  public boolean isConnected(String sessionId) {
    return tokenFor(sessionId) != null;
  }

  public void logout(String sessionId) {
    if (sessionId == null || sessionId.isBlank()) return;
    UserToken stored = sessions.remove(sessionId);
    if (stored == null || !isConfigured()) return;

    // Remove local access immediately, then ask GitHub to revoke this OAuth token.
    // A remote failure must never keep the local browser session alive.
    try {
      http.method(HttpMethod.DELETE).uri("https://api.github.com/applications/{clientId}/token", clientId)
        .headers(headers -> headers.setBasicAuth(clientId, clientSecret))
        .header("Content-Type", MediaType.APPLICATION_JSON_VALUE)
        .body(Map.of("access_token", stored.token()))
        .retrieve().toBodilessEntity();
    } catch (RuntimeException ignored) {
      // Local session is already invalidated. The user can also revoke the app in GitHub settings.
    }
  }

  private boolean constantTimeEquals(String first, String second) {
    if (first == null || second == null) return false;
    return java.security.MessageDigest.isEqual(
      first.getBytes(java.nio.charset.StandardCharsets.UTF_8),
      second.getBytes(java.nio.charset.StandardCharsets.UTF_8));
  }

  private String url(String value) {
    return java.net.URLEncoder.encode(value, java.nio.charset.StandardCharsets.UTF_8);
  }

  public record AuthorizationRequest(String url, String state) {}
  private record UserToken(String token, long expiresAt) {}
}
