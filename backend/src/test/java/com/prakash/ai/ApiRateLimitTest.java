package com.prakash.ai;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.server.ResponseStatusException;

class ApiRateLimitTest {
  @Test
  void chatReturnsTooManyRequestsAfterThirtyRequestsFromSameAddress() {
    AiProviderService ai = mock(AiProviderService.class);
    when(ai.answer("ollama", "hello", null)).thenReturn("ok");
    ApiController controller = new ApiController(
      ai, mock(CopilotProviderService.class), mock(CopilotOAuthService.class));
    MockHttpServletRequest request = new MockHttpServletRequest();
    request.setRemoteAddr("192.0.2.10");

    for (int i = 0; i < 30; i++) {
      assertEquals("ok", controller.chat(Map.of("message", "hello", "provider", "ollama"), request).get("answer"));
    }
    ResponseStatusException error = assertThrows(ResponseStatusException.class,
      () -> controller.chat(Map.of("message", "hello", "provider", "ollama"), request));
    assertEquals(429, error.getStatusCode().value());
  }
}
