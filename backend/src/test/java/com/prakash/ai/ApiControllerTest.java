package com.prakash.ai;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import jakarta.servlet.http.Cookie;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.server.ResponseStatusException;

class ApiControllerTest {
  @Test
  void statusDoesNotExposeSessionTokenOrSecrets() {
    AiProviderService ai = mock(AiProviderService.class);
    CopilotProviderService copilot = mock(CopilotProviderService.class);
    CopilotOAuthService oauth = mock(CopilotOAuthService.class);
    when(copilot.isEnabled()).thenReturn(true);
    when(copilot.isRuntimeStarted()).thenReturn(false);
    when(oauth.isConfigured()).thenReturn(true);
    when(oauth.isConnected("opaque-session")).thenReturn(true);

    ApiController controller = new ApiController(ai, copilot, oauth);
    MockHttpServletRequest request = new MockHttpServletRequest();
    request.setCookies(new Cookie("PRAKASH_COPILOT_SESSION", "opaque-session"));

    Map<String, Object> status = controller.copilotStatus(request);
    assertEquals(true, status.get("connected"));
    assertEquals(true, status.get("liveRequestsEnabled"));
    assertFalse(status.containsKey("token"));
    assertFalse(status.containsKey("access_token"));
    assertFalse(status.toString().contains("opaque-session"));
  }

  @Test
  void chatRejectsBlankPrompt() {
    ApiController controller = new ApiController(
      mock(AiProviderService.class), mock(CopilotProviderService.class), mock(CopilotOAuthService.class));
    MockHttpServletRequest request = new MockHttpServletRequest();
    ResponseStatusException error = assertThrows(ResponseStatusException.class,
      () -> controller.chat(Map.of("message", "   "), request));
    assertEquals(400, error.getStatusCode().value());
  }

  @Test
  void chatRejectsOversizedPrompt() {
    ApiController controller = new ApiController(
      mock(AiProviderService.class), mock(CopilotProviderService.class), mock(CopilotOAuthService.class));
    MockHttpServletRequest request = new MockHttpServletRequest();
    ResponseStatusException error = assertThrows(ResponseStatusException.class,
      () -> controller.chat(Map.of("message", "x".repeat(20001)), request));
    assertEquals(400, error.getStatusCode().value());
  }
}
