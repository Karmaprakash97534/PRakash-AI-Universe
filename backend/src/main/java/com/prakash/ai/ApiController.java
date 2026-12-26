package com.prakash.ai;

import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
public class ApiController {
  private static final String COPILOT_SESSION_COOKIE = "PRAKASH_COPILOT_SESSION";
  private static final String COPILOT_OAUTH_STATE_COOKIE = "PRAKASH_COPILOT_OAUTH_STATE";
  private final AiProviderService ai;
  private final CopilotProviderService copilot;
  private final CopilotOAuthService copilotOAuth;
  private final RequestRateLimitService rateLimits;

  @Value("${ai.copilot.cookie.secure:false}") private boolean secureCookie;
  @Value("${ai.copilot.frontend-url:http://localhost:5173/#copilot-setup}") private String frontendUrl;

  @Autowired
  public ApiController(AiProviderService ai, CopilotProviderService copilot,
      CopilotOAuthService copilotOAuth, RequestRateLimitService rateLimits) {
    this.ai = ai;
    this.copilot = copilot;
    this.copilotOAuth = copilotOAuth;
    this.rateLimits = rateLimits;
  }

  public ApiController(AiProviderService ai, CopilotProviderService copilot,
      CopilotOAuthService copilotOAuth) {
    this(ai, copilot, copilotOAuth, new RequestRateLimitService());
  }

  @GetMapping("/health")
  public Map<String, Object> health() {
    return Map.of("status", "ok", "service", "PRakash AI Universe API",
      "providers", java.util.List.of("ollama", "openai-compatible", "github-copilot"));
  }

  @GetMapping("/copilot/status")
  public Map<String, Object> copilotStatus(HttpServletRequest request) {
    String sessionId = cookieValue(request, COPILOT_SESSION_COOKIE);
    return Map.of(
      "provider", "github-copilot-sdk",
      "enabled", copilot.isEnabled(),
      "sdkIntegrated", true,
      "runtimeStarted", copilot.isRuntimeStarted(),
      "oauthConfigured", copilotOAuth.isConfigured(),
      "connected", copilotOAuth.isConnected(sessionId),
      "liveRequestsEnabled", copilot.isEnabled() && copilotOAuth.isConnected(sessionId),
      "message", !copilot.isEnabled()
        ? "Copilot SDK is integrated but disabled. Set COPILOT_ENABLED=true on the backend."
        : !copilotOAuth.isConfigured()
          ? "Configure the GitHub OAuth app client ID and secret on the backend."
          : copilotOAuth.isConnected(sessionId)
            ? "Your GitHub session is connected. Copilot entitlement is checked by GitHub when a request is made."
            : "Connect your GitHub account to use your own Copilot subscription."
    );
  }

  @GetMapping("/copilot/oauth/start")
  public ResponseEntity<Void> startCopilotOAuth(HttpServletRequest request) {
    enforceRateLimit(request, "oauth-start", 10, 600_000);
    try {
      var authorization = copilotOAuth.createAuthorizationRequest();
      ResponseCookie stateCookie = ResponseCookie.from(COPILOT_OAUTH_STATE_COOKIE, authorization.state())
        .httpOnly(true).secure(secureCookie).sameSite("Lax").path("/api/copilot/oauth")
        .maxAge(java.time.Duration.ofMinutes(10)).build();
      return ResponseEntity.status(HttpStatus.FOUND).header(HttpHeaders.SET_COOKIE, stateCookie.toString())
        .location(URI.create(authorization.url())).build();
    } catch (IllegalStateException ex) {
      throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, ex.getMessage());
    }
  }

  @GetMapping("/copilot/oauth/callback")
  public ResponseEntity<Void> copilotOAuthCallback(@RequestParam String code, @RequestParam String state, HttpServletRequest request) {
    try {
      String browserState = cookieValue(request, COPILOT_OAUTH_STATE_COOKIE);
      String sessionId = copilotOAuth.exchangeCode(code, state, browserState);
      ResponseCookie cookie = ResponseCookie.from(COPILOT_SESSION_COOKIE, sessionId)
        .httpOnly(true).secure(secureCookie).sameSite("Lax").path("/api")
        .maxAge(java.time.Duration.ofHours(8)).build();
      ResponseCookie clearState = ResponseCookie.from(COPILOT_OAUTH_STATE_COOKIE, "")
        .httpOnly(true).secure(secureCookie).sameSite("Lax").path("/api/copilot/oauth")
        .maxAge(java.time.Duration.ZERO).build();
      return ResponseEntity.status(HttpStatus.FOUND).header(HttpHeaders.SET_COOKIE, cookie.toString())
        .header(HttpHeaders.SET_COOKIE, clearState.toString()).location(URI.create(frontendUrl)).build();
    } catch (IllegalArgumentException ex) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, ex.getMessage());
    } catch (RuntimeException ex) {
      throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "GitHub OAuth could not be completed. Check backend configuration and callback URL.");
    }
  }

  @PostMapping("/copilot/logout")
  public ResponseEntity<Map<String, String>> logoutCopilot(HttpServletRequest request) {
    copilotOAuth.logout(cookieValue(request, COPILOT_SESSION_COOKIE));
    ResponseCookie cookie = ResponseCookie.from(COPILOT_SESSION_COOKIE, "")
      .httpOnly(true).secure(secureCookie).sameSite("Lax").path("/api")
      .maxAge(java.time.Duration.ZERO).build();
    return ResponseEntity.ok().header(HttpHeaders.SET_COOKIE, cookie.toString())
      .body(Map.of("message", "GitHub Copilot session disconnected."));
  }

  @PostMapping("/chat")
  public Map<String, Object> chat(@RequestBody Map<String, Object> request, HttpServletRequest httpRequest) {
    enforceRateLimit(httpRequest, "chat", 30, 60_000);
    String prompt = String.valueOf(request.getOrDefault("message", "")).trim();
    String provider = String.valueOf(request.getOrDefault("provider", "ollama"));
    boolean compare = Boolean.parseBoolean(String.valueOf(request.getOrDefault("compare", false)));
    if (prompt.isBlank()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Message cannot be empty.");
    if (prompt.length() > 20000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Message is too long (maximum 20,000 characters).");
    try {
      if (compare) return Map.of("compare", true, "results", ai.compare(prompt));
      String token = isCopilot(provider)
        ? copilotOAuth.tokenFor(cookieValue(httpRequest, COPILOT_SESSION_COOKIE)) : null;
      return Map.of("compare", false, "provider", provider, "answer", ai.answer(provider, prompt, token));
    } catch (IllegalArgumentException ex) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, ex.getMessage());
    } catch (org.springframework.web.client.RestClientException ex) {
      throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Could not reach the selected AI provider. Check its URL, availability, and credentials.");
    } catch (IllegalStateException ex) {
      throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, ex.getMessage());
    }
  }

  private void enforceRateLimit(HttpServletRequest request, String action, int limit, long windowMillis) {
    String remoteAddress = request.getRemoteAddr();
    String key = action + ":" + (remoteAddress == null || remoteAddress.isBlank() ? "unknown" : remoteAddress);
    if (!rateLimits.allow(key, limit, windowMillis)) {
      throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Too many requests. Please wait and try again.");
    }
  }

  private boolean isCopilot(String provider) {
    return provider.equalsIgnoreCase("copilot") || provider.equalsIgnoreCase("github-copilot")
      || provider.equalsIgnoreCase("microsoft-copilot");
  }

  private String cookieValue(HttpServletRequest request, String name) {
    if (request.getCookies() == null) return null;
    for (var cookie : request.getCookies()) if (name.equals(cookie.getName())) return cookie.getValue();
    return null;
  }
}
