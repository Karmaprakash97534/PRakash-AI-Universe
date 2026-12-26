package com.prakash.ai;

import com.microsoft.copilot.CopilotClient;
import com.microsoft.copilot.rpc.CopilotClientMode;
import com.microsoft.copilot.rpc.CopilotClientOptions;
import com.microsoft.copilot.rpc.CreateSessionOptions;
import com.microsoft.copilot.rpc.MessageOptions;
import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class CopilotProviderService {
  @Value("${ai.copilot.enabled:false}")
  private boolean enabled;

  @Value("${ai.copilot.model:auto}")
  private String model;

  private volatile CopilotClient client;

  public boolean isEnabled() {
    return enabled;
  }

  public boolean isRuntimeStarted() {
    return client != null;
  }

  public String answer(String prompt) {
    if (!enabled) {
      throw new IllegalStateException("GitHub Copilot is disabled. Set COPILOT_ENABLED=true after configuring an eligible Copilot account.");
    }

    try {
      CopilotClient activeClient = getClient();
      try (var session = activeClient.createSession(new CreateSessionOptions().setModel(model)).get()) {
        var response = session.sendAndWait(new MessageOptions().setPrompt(prompt)).get();
        if (response == null || response.getData() == null || response.getData().content() == null) {
          throw new IllegalStateException("GitHub Copilot returned an empty response.");
        }
        return response.getData().content();
      }
    } catch (InterruptedException ex) {
      Thread.currentThread().interrupt();
      throw new IllegalStateException("Copilot request was interrupted.", ex);
    } catch (Exception ex) {
      throw new IllegalStateException("Copilot request failed. Verify the Copilot subscription, authentication, runtime platform and backend logs.", ex);
    }
  }

  private CopilotClient getClient() throws Exception {
    CopilotClient current = client;
    if (current != null) return current;
    synchronized (this) {
      if (client == null) {
        var options = new CopilotClientOptions().setMode(CopilotClientMode.EMPTY);
        var created = new CopilotClient(options);
        try {
          created.start().get();
          client = created;
        } catch (Exception ex) {
          try { created.stop().get(); } catch (Exception ignored) { }
          throw ex;
        }
      }
      return client;
    }
  }

  @PreDestroy
  public void shutdown() {
    CopilotClient current = client;
    if (current != null) {
      try { current.stop().get(); } catch (Exception ignored) { }
      client = null;
    }
  }
}
