/**
 * Retry configuration for network requests
 */
interface RetryConfig {
  maxAttempts: number;
  initialDelayMs: number;
  maxDelayMs: number;
  backoffMultiplier: number;
  /** Return false to stop retrying for this error (e.g. a 4xx response). */
  shouldRetry?: (error: unknown) => boolean;
}

const DEFAULT_RETRY_CONFIG: RetryConfig = {
  maxAttempts: 3,
  initialDelayMs: 1000, // 1 second
  maxDelayMs: 10000, // 10 seconds
  backoffMultiplier: 2,
};

/**
 * Retry a promise-based operation with exponential backoff
 * @param operation Function that returns a promise
 * @param config Retry configuration
 * @param operationName Name for logging
 */
export async function retryWithBackoff<T>(
  operation: () => Promise<T>,
  config: Partial<RetryConfig> = {},
  operationName: string = "Operation",
): Promise<T> {
  const finalConfig = { ...DEFAULT_RETRY_CONFIG, ...config };
  let lastError: Error | null = null;
  let delay = finalConfig.initialDelayMs;

  for (let attempt = 1; attempt <= finalConfig.maxAttempts; attempt++) {
    try {
      console.log(
        `[Retry] ${operationName} - Attempt ${attempt}/${finalConfig.maxAttempts}`,
      );
      return await operation();
    } catch (error) {
      lastError = error instanceof Error ? error : new Error(String(error));
      console.error(
        `[Retry] ${operationName} - Attempt ${attempt} failed:`,
        lastError.message,
      );

      if (finalConfig.shouldRetry && !finalConfig.shouldRetry(error)) {
        break;
      }

      if (attempt < finalConfig.maxAttempts) {
        console.log(`[Retry] Waiting ${delay}ms before retry...`);
        await new Promise((resolve) => setTimeout(resolve, delay));
        delay = Math.min(
          delay * finalConfig.backoffMultiplier,
          finalConfig.maxDelayMs,
        );
      }
    }
  }

  throw (
    lastError ||
    new Error(
      `${operationName} failed after ${finalConfig.maxAttempts} attempts`,
    )
  );
}

/**
 * Check if an error is a timeout
 */
export function isTimeoutError(error: unknown): boolean {
  if (error instanceof Error) {
    return (
      error.message.includes("timeout") ||
      error.message.includes("Timeout") ||
      error.message.includes("ETIMEDOUT") ||
      error.message.includes("ECONNREFUSED")
    );
  }
  return false;
}

/**
 * Check if an error is a network error
 */
export function isNetworkError(error: unknown): boolean {
  if (error instanceof Error) {
    return (
      error.message.includes("Network") ||
      error.message.includes("network") ||
      error.message.includes("ENOTFOUND") ||
      error.message.includes("ECONNREFUSED") ||
      error.message.includes("EHOSTUNREACH")
    );
  }
  return false;
}
