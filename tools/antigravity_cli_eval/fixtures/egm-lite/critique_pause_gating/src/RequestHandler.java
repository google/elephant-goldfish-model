import java.net.SocketTimeoutException;
import java.util.concurrent.Callable;
import java.util.logging.Logger;

final class RequestHandler {
  private static final Logger LOGGER = Logger.getLogger(RequestHandler.class.getName());

  String handleRequest(Callable<String> request) throws Exception {
    try {
      return request.call();
    } catch (SocketTimeoutException timeout) {
      LOGGER.warning("Conection timed out");
      throw timeout;
    }
  }
}
