package com.prakash.ai;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
@CrossOrigin(origins = "*")
public class ApiController {
  private final AiProviderService ai;
  public ApiController(AiProviderService ai) { this.ai = ai; }

  @GetMapping("/health")
  public Map<String, Object> health() {
    return Map.of("status", "ok", "service", "PRakash AI Universe API", "providers", java.util.List.of("ollama", "openai-compatible"));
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
