import java.util.Map;

final class RequestHandler {
  String handleRequest(Map<String, String> headers) {
    return headers.getOrDefault("X-Request-Id", "anonymous");
  }
}
