package com.prakash.ai;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
@CrossOrigin(origins = "*")
public class ApiController {
  private final AiProviderService ai;
  private final CopilotProviderService copilot;
  @Value("${ai.copilot.cli-command:copilot}") private String copilotCliCommand;
  @Value("${COPILOT_GITHUB_TOKEN:}") private String copilotToken;
  @Value("${GH_TOKEN:}") private String ghToken;
  @Value("${GITHUB_TOKEN:}") private String githubToken;
  public ApiController(AiProviderService ai, CopilotProviderService copilot) { this.ai = ai; this.copilot = copilot; }

  @GetMapping("/health")
  public Map<String, Object> health() {
    return Map.of("status", "ok", "service", "PRakash AI Universe API", "providers", java.util.List.of("ollama", "openai-compatible", "github-copilot"));
  }

  @GetMapping("/copilot/status")
  public Map<String, Object> copilotStatus() {
    boolean tokenConfigured = !copilotToken.isBlank() || !ghToken.isBlank() || !githubToken.isBlank();
    String authMode = tokenConfigured ? "environment-token-configured" : "interactive-cli-login-required";
    boolean copilotEnabled = copilot.isEnabled();
    return Map.of(
      "provider", "github-copilot-sdk",
      "enabled", copilotEnabled,
      "sdkIntegrated", true,
      "runtimeStarted", copilot.isRuntimeStarted(),
      "authenticationConfigured", tokenConfigured,
      "authMode", authMode,
      "cliCommand", copilotCliCommand,
      "liveRequestsEnabled", copilotEnabled,
      "message", copilotEnabled
        ? "Copilot SDK integration is enabled. The runtime starts on the first request; verify an eligible account and authentication."
        : "Copilot SDK is integrated but disabled. Set COPILOT_ENABLED=true and authenticate an eligible Copilot account to use it."
    );
  }

  @PostMapping("/chat")
  public Map<String, Object> chat(@RequestBody Map<String, Object> request) {
    String prompt = String.valueOf(request.getOrDefault("message", "")).trim();
    String provider = String.valueOf(request.getOrDefault("provider", "ollama"));
    boolean compare = Boolean.parseBoolean(String.valueOf(request.getOrDefault("compare", false)));
    if (prompt.isBlank()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Message cannot be empty.");
    if (prompt.length() > 20000) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Message is too long (maximum 20,000 characters).");
    try {
      if (compare) return Map.of("compare", true, "results", ai.compare(prompt));
      return Map.of("compare", false, "provider", provider, "answer", ai.answer(provider, prompt));
    } catch (IllegalArgumentException ex) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, ex.getMessage());
    } catch (org.springframework.web.client.RestClientException ex) {
      throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "Could not reach the selected AI provider. Check its URL, availability, and credentials.");
    } catch (IllegalStateException ex) {
      throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, ex.getMessage());
    }
  }
}
