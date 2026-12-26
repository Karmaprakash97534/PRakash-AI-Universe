package com.prakash.ai;

import java.util.Map;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
@CrossOrigin(origins = "*")
public class ApiController {
  @GetMapping("/health")
  public Map<String, Object> health() { return Map.of("status", "ok", "service", "PRakash AI Universe API"); }

  @PostMapping("/chat")
  public Map<String, Object> chat(@RequestBody Map<String, Object> request) {
    String provider = String.valueOf(request.getOrDefault("provider", "ollama"));
    String message = String.valueOf(request.getOrDefault("message", ""));
    return Map.of("answer", "API connected. Configure the " + provider + " provider adapter to process prompts. Received: " + message,
      "provider", provider, "compare", Boolean.parseBoolean(String.valueOf(request.getOrDefault("compare", false))),
      "note", "This starter endpoint does not call an external AI model yet.");
  }
}
