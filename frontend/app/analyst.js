import { useEffect, useRef, useState } from 'react';

import { dateLabel, signed, usd } from './format';

const examples = [
  ['Explain the P&L change', 'What drove P&L from Jan 9 to Jan 12?'],
  ['Stress rates by +50 bp', 'Run a +50 bp stress scenario'],
];

function Answer({ report }) {
  const top = report.positions[0];
  const driver = Object.entries(report.drivers).sort((a, b) => Math.abs(Number(b[1])) - Math.abs(Number(a[1])))[0];
  return <div className="answer">
    <p><strong>{report.label} changed by {signed(report.change)}</strong> from {dateLabel(report.reference_date)} to {dateLabel(report.as_of)} and closed at {usd(report.current)}.</p>
    {top && <p>{top.book} contributed {signed(top.change)}, the largest position move.
      {driver && <> {report.driver_basis === 'closing_day' ? 'On the closing day, ' : 'Across the comparison, '}
        <strong>{driver[0].toLowerCase()}</strong> was the largest driver ({signed(driver[1])}).</>}
    </p>}
  </div>;
}

function Reply({ message, running, latest, openReport, editQuestion }) {
  const [expanded, setExpanded] = useState(null);
  const open = expanded ?? latest;
  const traceId = `trace-${message.id}`;
  return <article className="reply" aria-label="Analyst response">
    {message.report && <Answer report={message.report} />}
    {message.error && <div className="chat-error"><p role="alert">{message.error}</p><button type="button" className="quiet-action" onClick={() => editQuestion(message.question)}>Edit question</button></div>}
    <div className="trace">
      <button type="button" className="trace-toggle" aria-expanded={open} aria-controls={traceId} onClick={() => setExpanded(!open)}>
        <span>{running ? 'Investigating' : 'Tool activity'}</span>
        <span className="trace-count">{message.activity.length} {message.activity.length === 1 ? 'step' : 'steps'} <span aria-hidden="true" className="indicator">{open ? '−' : '+'}</span></span>
      </button>
      <ol id={traceId} hidden={!open}>
        {message.activity.map((step, index) => <li key={`${index}-${step.tool}`}>
          <div><strong>{step.label}</strong> <code>{step.tool}</code></div><p>{step.detail}</p>
        </li>)}
      </ol>
    </div>
    {message.report && <button type="button" className="quiet-action" onClick={() => openReport(message.report)}>Open close report <span aria-hidden="true">↗</span></button>}
  </article>;
}

export function Analyst({ messages, running, ask, openReport }) {
  const [question, setQuestion] = useState('');
  const field = useRef(null);
  const transcript = useRef(null);
  const followTail = useRef(true);
  const positionedReply = useRef(null);
  const latest = messages.at(-1);

  useEffect(() => {
    const region = transcript.current;
    if (!region || !followTail.current || !latest) return;
    if (!latest.report && !latest.error) {
      region.scrollTop = region.scrollHeight;
    } else if (positionedReply.current !== latest.id) {
      positionedReply.current = latest.id;
      region.scrollTop += region.lastElementChild.getBoundingClientRect().top - region.getBoundingClientRect().top;
    }
  }, [latest]);

  function submit(value) {
    if (!value.trim() || running) return;
    followTail.current = true;
    setQuestion('');
    ask(value);
    field.current?.focus({ preventScroll: true });
  }

  function editQuestion(value) {
    setQuestion(value);
    field.current?.focus();
  }

  return <section className="chat" id="analyst" data-empty={!latest} aria-labelledby="analyst-title" tabIndex={-1}>
    <header className="analyst-header">
      <h2 id="analyst-title">Analyst</h2>
      {running && <span className="running-label"><i aria-hidden="true" /> Running</span>}
    </header>
    <p className="sr-only" role="status">{running ? (latest?.activity.at(-1)?.label || 'Investigation started') : latest?.report ? 'Investigation completed.' : ''}</p>
    <div ref={transcript} className="transcript" role="region" aria-label="Investigation conversation" tabIndex={latest ? 0 : undefined}
      onScroll={event => {
        const element = event.currentTarget;
        followTail.current = element.scrollHeight - element.scrollTop - element.clientHeight < 64;
      }}>
      {latest ? messages.map(message => <div key={message.id} className="exchange">
        <p className="user-message">{message.question}</p>
        <Reply message={message} running={running && message.id === latest.id} latest={message.id === latest.id}
          openReport={openReport} editQuestion={editQuestion} />
      </div>) : <div className="analyst-empty">
        <p>Ask about P&L, VaR, expected shortfall, or rate stress.</p>
        <div className="examples">{examples.map(([label, sample]) => <button key={sample} type="button" onClick={() => submit(sample)}>
          {label}<span aria-hidden="true">↗</span>
        </button>)}</div>
      </div>}
    </div>
    <form className="composer" onSubmit={event => { event.preventDefault(); submit(question); }}>
      <label htmlFor="analyst-question" className="sr-only">Ask an investigation question</label>
      <textarea ref={field} id="analyst-question" aria-describedby="composer-help" rows={2} maxLength={500} value={question}
        onChange={event => setQuestion(event.target.value)}
        onKeyDown={event => {
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            submit(question);
          }
        }} placeholder="Ask a question…" />
      <span id="composer-help" className="sr-only">Enter sends the question. Shift and Enter adds a new line.</span>
      <button aria-label="Send question" title="Send question" disabled={running || !question.trim()}><span aria-hidden="true">↑</span></button>
    </form>
  </section>;
}
