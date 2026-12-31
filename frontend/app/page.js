'use client';

import { useEffect, useRef, useState } from 'react';

import { Analyst } from './analyst';
import { Dashboard } from './dashboard';
import { readReport } from './risk-client';

export default function Workspace() {
  const [report, setReport] = useState(null);
  const [initialError, setInitialError] = useState('');
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [messages, setMessages] = useState([]);
  const [running, setRunning] = useState(false);
  const [view, setView] = useState('dashboard');
  const inFlight = useRef(false);
  const messageSequence = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch('/api/risk', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ metric: 'pnl', as_of: '2026-01-12' }), signal: controller.signal });
        if (!response.ok) throw new Error('The sample close report could not be loaded.');
        const sample = await response.json();
        setReport(current => current || sample);
      } catch (error) {
        if (error.name !== 'AbortError') setInitialError(error.message);
      }
    }
    load();
    return () => controller.abort();
  }, [loadAttempt]);

  function retry() {
    setInitialError('');
    setLoadAttempt(count => count + 1);
  }

  function show(target) {
    setView(target);
    requestAnimationFrame(() => document.getElementById(target === 'dashboard' ? 'close-report' : 'analyst')?.focus());
  }

  async function ask(question) {
    const trimmed = question.trim();
    if (!trimmed || inFlight.current) return;
    const id = ++messageSequence.current;
    inFlight.current = true;
    setRunning(true);
    setView('chat');
    setMessages(current => [...current, { id, question: trimmed, activity: [] }]);
    function update(change) {
      setMessages(current => current.map(message => message.id === id ? change(message) : message));
    }
    try {
      const result = await readReport(trimmed, report, activity => update(message => ({ ...message, activity: [...message.activity, activity] })));
      update(message => ({ ...message, report: result }));
      setReport(result);
    } catch (error) {
      update(message => ({ ...message, error: error.message }));
    } finally {
      setRunning(false);
      inFlight.current = false;
    }
  }

  return <div className="shell" data-view={view}>
    <a className="skip-link" href="#workspace">Skip to workspace</a>
    <header className="masthead">
      <div className="brand"><span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>Risk Pilot</div>
      <nav className="desk-nav" aria-label="Workspace panes">
        <button type="button" aria-controls="close-report" aria-pressed={view === 'dashboard'} onClick={() => show('dashboard')}>Close report</button>
        <button type="button" aria-controls="analyst" aria-pressed={view === 'chat'} onClick={() => show('chat')}>Analyst</button>
      </nav>
      <span className="dataset-label"><i aria-hidden="true" /> Simulation</span>
    </header>
    <main className="workspace" id="workspace" tabIndex={-1}>
      <Dashboard report={report} error={initialError} onRetry={retry} />
      <Analyst messages={messages} running={running} ask={ask} openReport={result => { setReport(result); show('dashboard'); }} />
    </main>
  </div>;
}
