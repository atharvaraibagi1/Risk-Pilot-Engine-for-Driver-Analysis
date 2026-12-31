export async function readReport(question, context, onActivity) {
  const response = await fetch('/api/risk', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/x-ndjson' },
    body: JSON.stringify({ question, context_as_of: context?.as_of, context_reference_date: context?.reference_date,
      context_metric: context?.metric }),
  });
  if (!response.ok || !response.body || !response.headers.get('Content-Type')?.includes('ndjson')) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === 'string' ? error.detail : 'The investigation could not start.');
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  let report;
  function handle(line) {
    if (!line.trim()) return;
    const event = JSON.parse(line);
    if (event.type === 'activity') onActivity(event);
    if (event.type === 'report') report = event.report;
    if (event.type === 'error') throw new Error(event.message);
  }
  try {
    for (;;) {
      const chunk = await reader.read();
      if (chunk.done) break;
      const lines = (buffer + chunk.value).split('\n');
      buffer = lines.pop();
      for (const line of lines) handle(line);
    }
    handle(buffer);
    if (!report) throw new Error('The investigation ended before a report was saved.');
    return report;
  } finally {
    await reader.cancel();
  }
}
