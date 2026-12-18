import { get } from '@vercel/blob';
import { createHash, timingSafeEqual } from 'node:crypto';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

const allowed = new Set(['bdl_nba.sqlite', 'minutes_model.pkl']);

export async function GET(request: Request, context: { params: Promise<{ file: string }> }) {
  const expected = process.env.NBA_MODEL_INPUTS_TOKEN;
  const supplied = request.headers.get('authorization')?.match(/^Bearer (.+)$/i)?.[1];
  if (!expected || !supplied || !timingSafeEqual(
    createHash('sha256').update(expected).digest(),
    createHash('sha256').update(supplied).digest(),
  )) {
    return new Response('Unauthorized', { status: 401, headers: { 'Cache-Control': 'no-store' } });
  }
  const { file } = await context.params;
  if (!allowed.has(file)) return new Response('Not found', { status: 404 });
  const token = process.env.PRIVATE_READ_WRITE_TOKEN;
  if (!token) return new Response('Storage unavailable', { status: 503 });
  const blob = await get(`private/${file}`, { access: 'private', token, useCache: false });
  if (!blob || blob.statusCode !== 200) return new Response('Not found', { status: 404 });
  return new Response(blob.stream, {
    headers: {
      'Content-Type': 'application/octet-stream',
      'Content-Disposition': `attachment; filename="${file}"`,
      'Cache-Control': 'private, no-store',
      'X-Content-Type-Options': 'nosniff',
    },
  });
}
