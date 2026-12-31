import { useState } from 'react';

import { axisLabel, dateLabel, signed, usd } from './format';

function Drivers({ report }) {
  const items = Object.entries(report.drivers).sort((a, b) => Math.abs(Number(b[1])) - Math.abs(Number(a[1])));
  const largest = Math.max(1, ...items.map(([, value]) => Math.abs(Number(value))));
  const magnitude = 10 ** Math.floor(Math.log10(largest));
  const extent = Math.ceil(largest / magnitude) * magnitude;
  const closingDay = report.driver_basis === 'closing_day';
  return <section className="report-section" aria-labelledby="driver-heading">
    <div className="section-title"><h2 id="driver-heading">{closingDay ? 'Closing-day drivers' : 'Change drivers'}</h2><p>USD contribution</p></div>
    <p className="sr-only">A signed contribution chart. Decreases extend left of zero and increases extend right.</p>
    <div className="driver-axis" aria-hidden="true"><div><span>−{axisLabel(extent)}</span><span>0</span><span>+{axisLabel(extent)}</span></div></div>
    <ul className="driver-list">
      {items.map(([name, value]) => <li key={name} className="driver-row">
        <span>{name}</span>
        <div className="driver-track" aria-hidden="true">
          <i className={Number(value) < 0 ? 'decrease' : 'increase'} style={{ width: `${50 * Math.abs(Number(value)) / extent}%` }} />
        </div>
        <strong data-negative={Number(value) < 0}>{signed(value)}</strong>
      </li>)}
    </ul>
  </section>;
}

function PositionLedger({ positions }) {
  const [openPosition, setOpenPosition] = useState(null);
  return <section className="report-section ledger" aria-labelledby="ledger-heading">
    <div className="section-title"><h2 id="ledger-heading">Position ledger</h2><p>{positions.length} positions</p></div>
    <table>
      <thead><tr><th scope="col">Book</th><th className="reference-column" scope="col">Reference</th><th scope="col">Close</th><th scope="col">Change</th></tr></thead>
      {positions.map(row => {
        const open = row.position_id === openPosition;
        const disclosureId = `position-detail-${row.position_id}`;
        return <tbody key={row.position_id}>
          <tr>
            <th scope="row"><button type="button" className="row-action" aria-expanded={open} aria-controls={disclosureId}
              onClick={() => setOpenPosition(open ? null : row.position_id)}><span className="indicator" aria-hidden="true">{open ? '−' : '+'}</span>{row.book}</button></th>
            <td className="reference-column">{usd(row.previous)}</td><td>{usd(row.current)}</td>
            <td data-negative={Number(row.change) < 0}>{signed(row.change)}</td>
          </tr>
          <tr id={disclosureId} hidden={!open} className="position-detail"><td colSpan={4}>
            <dl><div><dt>Position</dt><dd><code>{row.position_id}</code></dd></div><div><dt>Instrument</dt><dd><code>{row.instrument_id}</code></dd></div>
              <div><dt>Reference</dt><dd>{usd(row.previous)}</dd></div><div><dt>DV01</dt><dd>{usd(row.dv01)}/bp</dd></div></dl>
          </td></tr>
        </tbody>;
      })}
    </table>
  </section>;
}

function Evidence({ report }) {
  const { reconciliation, evidence, controls } = report;
  return <details className="evidence">
    <summary><span>Reconciliation and evidence</span>
      <span className="verification" data-review={reconciliation.status !== 'passed'}>
        <span aria-hidden="true">{reconciliation.status === 'passed' ? '✓' : '!'}</span>{reconciliation.status === 'passed' ? 'Reconciled' : 'Review required'}
      </span>
    </summary>
    <p>{report.methodology}</p>
    <dl>
      <dt>Investigation</dt><dd><code>{report.investigation_id}</code></dd>
      <dt>Driver residual</dt><dd>{usd(reconciliation.driver_residual)}</dd>
      <dt>Allocation residual</dt><dd>{usd(reconciliation.allocation_residual)}</dd>
      <dt>Source batches</dt><dd><code>{evidence.batch_ids.join(', ')}</code></dd>
      <dt>Calculation runs</dt><dd><code>{evidence.calculation_run_ids.join(', ')}</code></dd>
      {controls && <><dt>Firm VaR limit</dt><dd>{controls.var_limit.status}</dd><dt>P&L anomaly</dt><dd>{controls.pnl_anomaly.status}</dd></>}
    </dl>
  </details>;
}

export function Dashboard({ report, error, onRetry }) {
  return <section className="dashboard" id="close-report" aria-labelledby="report-title" tabIndex={-1}>
    <header className="report-header">
      <div><h1 id="report-title">{report?.label || 'Close report'}</h1><p>USD Treasury portfolio</p></div>
      {report?.metric === 'stress' && <p className="stress-context">{report.shock_bps > 0 ? '+' : ''}{report.shock_bps} bp parallel shift</p>}
    </header>
    {!report && <div className="report-state">
      <p role={error ? 'alert' : 'status'}>{error || 'Loading the certified closes…'}</p>
      {error && <button type="button" className="quiet-action" onClick={onRetry}>Retry report</button>}
    </div>}
    {report && <>
      <div className="close-summary">
        <div className="lead-variance"><span>Net change</span><strong data-negative={Number(report.change) < 0}>{signed(report.change)}</strong></div>
        <dl className="closes">
          <div><dt>Reference <time dateTime={report.reference_date}>{dateLabel(report.reference_date)}</time></dt><dd>{usd(report.previous)}</dd></div>
          <div><dt>Close <time dateTime={report.as_of}>{dateLabel(report.as_of)}</time></dt><dd>{usd(report.current)}</dd></div>
        </dl>
      </div>
      <Drivers report={report} />
      <PositionLedger key={report.investigation_id} positions={report.positions} />
      <Evidence key={`evidence-${report.investigation_id}`} report={report} />
    </>}
  </section>;
}
