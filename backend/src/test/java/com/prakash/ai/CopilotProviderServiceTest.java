package com.prakash.ai;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CopilotProviderServiceTest {
  @Test
  void copilotIsDisabledByDefault() {
    CopilotProviderService service = new CopilotProviderService();
    assertFalse(service.isEnabled());
    assertFalse(service.isRuntimeStarted());
    IllegalStateException error = assertThrows(IllegalStateException.class,
      () -> service.answer("test prompt", "user-token"));
    assertTrue(error.getMessage().contains("disabled"));
  }

  @Test
  void userTokenIsRequiredBeforeStartingCopilotClient() throws Exception {
    CopilotProviderService service = new CopilotProviderService();
    var enabled = CopilotProviderService.class.getDeclaredField("enabled");
    enabled.setAccessible(true);
    enabled.setBoolean(service, true);

    IllegalStateException error = assertThrows(IllegalStateException.class,
      () -> service.answer("test prompt", null));
    assertTrue(error.getMessage().contains("Connect your own GitHub account"));
    assertFalse(service.isRuntimeStarted());
  }
}
