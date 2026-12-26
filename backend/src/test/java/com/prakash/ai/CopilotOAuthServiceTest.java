package com.prakash.ai;

import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.Field;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class CopilotOAuthServiceTest {
  private CopilotOAuthService configuredService() throws Exception {
    CopilotOAuthService service = new CopilotOAuthService(RestClient.builder());
    set(service, "clientId", "test-client-id");
    set(service, "clientSecret", "test-client-secret");
    set(service, "redirectUri", "http://localhost:8080/api/copilot/oauth/callback");
    return service;
  }

  private void set(Object target, String name, Object value) throws Exception {
    Field field = target.getClass().getDeclaredField(name);
    field.setAccessible(true);
    field.set(target, value);
  }

  @Test
  void authorizationStateIsBoundToInitiatingBrowser() throws Exception {
    CopilotOAuthService service = configuredService();
    var request = service.createAuthorizationRequest();

    IllegalArgumentException error = assertThrows(IllegalArgumentException.class,
      () -> service.exchangeCode("not-exchanged", request.state(), "different-browser-state"));

    assertTrue(error.getMessage().contains("did not match"));
  }

  @Test
  @SuppressWarnings("unchecked")
  void expiredAuthorizationStateIsRejected() throws Exception {
    CopilotOAuthService service = configuredService();
    var request = service.createAuthorizationRequest();
    Field field = CopilotOAuthService.class.getDeclaredField("pendingStates");
    field.setAccessible(true);
    Map<String, Long> pending = (Map<String, Long>) field.get(service);
    pending.put(request.state(), 1L);

    IllegalArgumentException error = assertThrows(IllegalArgumentException.class,
      () -> service.exchangeCode("not-exchanged", request.state(), request.state()));

    assertTrue(error.getMessage().contains("invalid or expired"));
  }

  @Test
  void oauthIsReportedUnconfiguredWhenCredentialsAreMissing() {
    CopilotOAuthService service = new CopilotOAuthService(RestClient.builder());
    assertFalse(service.isConfigured());
    assertThrows(IllegalStateException.class, service::createAuthorizationRequest);
  }

  @Test
  @SuppressWarnings("unchecked")
  void expiredUserSessionIsRejectedAndRemoved() throws Exception {
    CopilotOAuthService service = configuredService();
    Field field = CopilotOAuthService.class.getDeclaredField("sessions");
    field.setAccessible(true);
    Map<String, Object> sessions = (Map<String, Object>) field.get(service);
    Class<?> tokenType = Class.forName("com.prakash.ai.CopilotOAuthService$UserToken");
    var constructor = tokenType.getDeclaredConstructor(String.class, long.class);
    constructor.setAccessible(true);
    sessions.put("expired-session", constructor.newInstance("secret-token", 1L));

    assertNull(service.tokenFor("expired-session"));
    assertFalse(sessions.containsKey("expired-session"));
    assertFalse(service.isConnected("expired-session"));
  }

  @Test
  @SuppressWarnings("unchecked")
  void logoutImmediatelyInvalidatesLocalSession() throws Exception {
    CopilotOAuthService service = new CopilotOAuthService(RestClient.builder());
    Field field = CopilotOAuthService.class.getDeclaredField("sessions");
    field.setAccessible(true);
    Map<String, Object> sessions = (Map<String, Object>) field.get(service);
    Class<?> tokenType = Class.forName("com.prakash.ai.CopilotOAuthService$UserToken");
    var constructor = tokenType.getDeclaredConstructor(String.class, long.class);
    constructor.setAccessible(true);
    sessions.put("active-session", constructor.newInstance("secret-token", 4_000_000_000L));

    service.logout("active-session");

    assertNull(service.tokenFor("active-session"));
    assertFalse(sessions.containsKey("active-session"));
  }


  @Test
  @SuppressWarnings("unchecked")
  void sessionsRemainIsolatedAndLogoutDoesNotAffectAnotherUser() throws Exception {
    CopilotOAuthService service = new CopilotOAuthService(RestClient.builder());
    Field field = CopilotOAuthService.class.getDeclaredField("sessions");
    field.setAccessible(true);
    Map<String, Object> sessions = (Map<String, Object>) field.get(service);
    Class<?> tokenType = Class.forName("com.prakash.ai.CopilotOAuthService$UserToken");
    var constructor = tokenType.getDeclaredConstructor(String.class, long.class);
    constructor.setAccessible(true);
    long expiry = 4_000_000_000L;
    sessions.put("session-one", constructor.newInstance("token-one", expiry));
    sessions.put("session-two", constructor.newInstance("token-two", expiry));

    assertEquals("token-one", service.tokenFor("session-one"));
    assertEquals("token-two", service.tokenFor("session-two"));

    service.logout("session-one");

    assertNull(service.tokenFor("session-one"));
    assertEquals("token-two", service.tokenFor("session-two"));
  }

  @Test
  @SuppressWarnings("unchecked")
  void oauthStateCanOnlyBeConsumedOnce() throws Exception {
    CopilotOAuthService service = configuredService();
    var request = service.createAuthorizationRequest();
    Field field = CopilotOAuthService.class.getDeclaredField("pendingStates");
    field.setAccessible(true);
    Map<String, Long> pending = (Map<String, Long>) field.get(service);
    pending.put(request.state(), 4_000_000_000L);

    // The first callback consumes the state before attempting the remote token exchange.
    assertThrows(RuntimeException.class,
      () -> service.exchangeCode("test-code", request.state(), request.state()));
    assertFalse(pending.containsKey(request.state()));

    IllegalArgumentException replay = assertThrows(IllegalArgumentException.class,
      () -> service.exchangeCode("test-code", request.state(), request.state()));
    assertTrue(replay.getMessage().contains("invalid or expired"));
  }

}
