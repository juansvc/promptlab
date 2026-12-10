import { describe, expect, it } from 'vitest';
import { explainStatus, httpError } from './types';

describe('mensajes de error de los proveedores', () => {
  it('explica en español los errores frecuentes y conserva el mensaje original', async () => {
    const res = new Response(JSON.stringify({ error: { message: 'You have no credits remaining.' } }), { status: 429 });
    const e = await httpError(res, 'OpenAI');
    expect(e.message).toContain('la cuenta no tiene saldo suficiente');
    expect(e.message).toContain('Mensaje del proveedor: You have no credits remaining.');
  });
  it('distingue saldo, límite de peticiones, clave y modelo', () => {
    expect(explainStatus(400, 'Your credit balance is too low')).toContain('saldo');
    expect(explainStatus(429, 'Rate limit reached')).toContain('límite de peticiones');
    expect(explainStatus(401, 'invalid x-api-key')).toContain('clave');
    expect(explainStatus(404, 'model not found')).toContain('modelo');
  });
});
