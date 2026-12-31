const API = process.env.RISK_PILOT_API_URL || 'http://127.0.0.1:8000';

async function forward(path, method, body) {
  const headers = { 'Content-Type': 'application/json' };
  if (process.env.RISK_PILOT_API_TOKEN) headers.Authorization = `Bearer ${process.env.RISK_PILOT_API_TOKEN}`;
  try {
    const result = await fetch(`${API}${path}`, {
      method, headers, body, cache: 'no-store', signal: AbortSignal.timeout(45000),
    });
    return new Response(result.body, { status: result.status, headers: {
      'Content-Type': result.headers.get('Content-Type') || 'application/json', 'Cache-Control': 'no-cache, no-transform',
    } });
  } catch {
    return Response.json({ detail: 'The Risk Pilot API could not be reached.' }, { status: 503 });
  }
}

export function GET() {
  return forward('/api/catalog', 'GET');
}

export async function POST(request) {
  const body = await request.text();
  if (body.length > 4096) return Response.json({ detail: 'Request is too large.' }, { status: 413 });
  const streaming = request.headers.get('Accept') === 'application/x-ndjson';
  return forward(streaming ? '/api/investigations/stream' : '/api/investigations', 'POST', body);
}
