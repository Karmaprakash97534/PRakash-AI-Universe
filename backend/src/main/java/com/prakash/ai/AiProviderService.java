package com.prakash.ai;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

@Service
public class AiProviderService {
  private final RestClient http;
  private final CopilotProviderService copilot;
  @Value("\u0024{ai.ollama.base-url:http://localhost:11434}") private String ollamaBaseUrl;
  @Value("\u0024{ai.ollama.model:llama3.2}") private String ollamaModel;
  @Value("\u0024{ai.openai.base-url:https://api.openai.com/v1}") private String openAiBaseUrl;
  @Value("\u0024{ai.openai.api-key:}") private String openAiApiKey;
  @Value("\u0024{ai.openai.model:gpt-4o-mini}") private String openAiModel;

  public AiProviderService(RestClient.Builder builder, CopilotProviderService copilot) { this.http = builder.build(); this.copilot = copilot; }

  public String answer(String provider, String prompt) {
    return answer(provider, prompt, null);
  }

  public String answer(String provider, String prompt, String copilotUserToken) {
    return switch (provider.toLowerCase()) {
      case "ollama" -> askOllama(prompt);
      case "openai", "openai-compatible" -> askOpenAi(prompt);
      case "copilot", "github-copilot", "microsoft-copilot" -> copilotUserToken == null ? copilot.answer(prompt) : copilot.answer(prompt, copilotUserToken);
      default -> throw new IllegalArgumentException("Unsupported provider: " + provider);
    };
  }

  public List<Map<String, String>> compare(String prompt) {
    List<Map<String, String>> results = new ArrayList<>();
    try { results.add(Map.of("provider", "ollama", "answer", askOllama(prompt))); }
    catch (RuntimeException ex) { results.add(Map.of("provider", "ollama", "error", safeMessage(ex))); }
    try { results.add(Map.of("provider", "openai-compatible", "answer", askOpenAi(prompt))); }
    catch (RuntimeException ex) { results.add(Map.of("provider", "openai-compatible", "error", safeMessage(ex))); }
    return results;
  }

  private String askOllama(String prompt) {
    Map<?, ?> response = http.post().uri(trimSlash(ollamaBaseUrl) + "/api/chat")
      .contentType(MediaType.APPLICATION_JSON)
      .body(Map.of("model", ollamaModel, "stream", false,
        "messages", List.of(Map.of("role", "user", "content", prompt))))
      .retrieve().body(Map.class);
    if (response == null) throw new IllegalStateException("Ollama returned an empty response.");
    Object message = response.get("message");
    if (message instanceof Map<?, ?> map && map.get("content") != null) return String.valueOf(map.get("content"));
    throw new IllegalStateException("Unexpected Ollama response. Check the selected model and Ollama server.");
  }

  private String askOpenAi(String prompt) {
    if (openAiApiKey == null || openAiApiKey.isBlank())
      throw new IllegalStateException("OPENAI_API_KEY is not configured on the backend.");
    Map<?, ?> response = http.post().uri(trimSlash(openAiBaseUrl) + "/chat/completions")
      .contentType(MediaType.APPLICATION_JSON).headers(h -> h.setBearerAuth(openAiApiKey))
      .body(Map.of("model", openAiModel, "messages", List.of(Map.of("role", "user", "content", prompt))))
      .retrieve().body(Map.class);
    if (response == null || !(response.get("choices") instanceof List<?> choices) || choices.isEmpty())
      throw new IllegalStateException("Unexpected OpenAI-compatible response.");
    Object first = choices.get(0);
    if (first instanceof Map<?, ?> choice && choice.get("message") instanceof Map<?, ?> message && message.get("content") != null)
      return String.valueOf(message.get("content"));
    throw new IllegalStateException("The provider response did not contain message content.");
  }

  private String trimSlash(String value) { return value.endsWith("/") ? value.substring(0, value.length() - 1) : value; }
  private String safeMessage(RuntimeException ex) {
    if (ex instanceof RestClientResponseException httpError)
      return "Provider returned HTTP " + httpError.getStatusCode().value() + ". Check provider settings and quota.";
    return ex.getMessage() == null ? "Provider request failed." : ex.getMessage();
  }
}
