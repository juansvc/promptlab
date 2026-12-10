import type { ProviderId, Usage } from '../domain/types';
import type { RenderedPrompt } from '../domain/prompt';

export interface CallParams {
  model: string;
  prompt: RenderedPrompt;
  temperature: number | null;
  maxOutputTokens: number;
  apiKey: string;
  signal: AbortSignal;
  /** Semilla para el adaptador simulado (caso + repetición). */
  seed?: string;
  /** Referencia del caso, solo para el adaptador simulado. */
  mockExpected?: Record<string, string | number | null>;
}

export interface CallResult {
  text: string;
  usage: Usage | null;
  ttftMs: number | null;
  totalMs: number;
  streaming: boolean;
}

export class ProviderError extends Error {
  constructor(
    message: string,
    public readonly retryable: boolean,
    public readonly status?: number,
  ) {
    super(message);
  }
}

export interface ProviderAdapter {
  id: ProviderId;
  name: string;
  needsKey: boolean;
  call(p: CallParams): Promise<CallResult>;
}

/**
 * Lee un cuerpo SSE y llama a onEvent por cada bloque `data:`.
 * Registra el instante del primer fragmento con texto mediante onText.
 */
export async function readSSE(res: Response, onData: (data: string, event?: string) => void) {
  if (!res.body) throw new ProviderError('La respuesta no tiene cuerpo.', true);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buffer.search(/\r?\n\r?\n/)) !== -1) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx).replace(/^\r?\n\r?\n/, '');
      let event: string | undefined;
      const data: string[] = [];
      for (const line of block.split(/\r?\n/)) {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) data.push(line.slice(5).trimStart());
      }
      if (data.length) onData(data.join('\n'), event);
    }
  }
}

export async function httpError(res: Response, provider: string): Promise<ProviderError> {
  let detail = '';
  try {
    const body = await res.json();
    detail = body?.error?.message ?? body?.message ?? JSON.stringify(body).slice(0, 200);
  } catch {
    detail = res.statusText;
  }
  const retryable = res.status === 429 || res.status >= 500;
  return new ProviderError(`${provider}: ${explainStatus(res.status, detail)} (${res.status}). Mensaje del proveedor: ${detail}`, retryable, res.status);
}

/** Explicación en español de los errores más frecuentes; el mensaje original se conserva a continuación. */
export function explainStatus(status: number, detail: string): string {
  const noCredit = /credit|quota|billing|balance|saldo/i.test(detail);
  if (status === 401 || status === 403) return 'la clave no es válida, fue revocada o no tiene permiso; revisa la clave de API';
  if (status === 404) return 'el modelo no existe o la clave no tiene acceso a él; revisa el nombre exacto del modelo';
  if (noCredit && (status === 400 || status === 402 || status === 429)) return 'la cuenta no tiene saldo suficiente; añade crédito en el panel del proveedor';
  if (status === 429) return 'se superó el límite de peticiones; espera unos segundos y vuelve a intentarlo';
  if (status === 400) return 'el proveedor rechazó la petición, por ejemplo por un parámetro que el modelo no admite';
  if (status >= 500) return 'el proveedor tiene un problema temporal';
  return 'el proveedor devolvió un error';
}

export function networkError(e: unknown, provider: string): ProviderError {
  if (e instanceof DOMException && e.name === 'AbortError') throw e;
  if (e instanceof ProviderError) return e;
  if (e instanceof Error && !(e instanceof TypeError)) return new ProviderError(`${provider}: ${e.message}`, false);
  return new ProviderError(
    `No se pudo conectar con ${provider}. Puede ser un problema de red o que el proveedor no admita llamadas desde el navegador (CORS).`,
    true,
  );
}
