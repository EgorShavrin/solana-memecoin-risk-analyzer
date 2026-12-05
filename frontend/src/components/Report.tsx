import type { FindingOut, ScanReport } from "../api/contract.gen";
import { compact, explorerUrl, pct, shortAddress, sol, timeOnly, usd } from "../lib/format";

const OVERALL_TEXT: Record<ScanReport["overall"], string> = {
  HIGH: "High risk",
  ELEVATED: "Elevated risk",
  LOW: "Low risk",
  INCOMPLETE: "Incomplete scan",
};

const STATUS_ICON: Record<FindingOut["status"], string> = {
  danger: "!",
  warning: "▲",
  ok: "✓",
  unknown: "?",
};

export function Report({ report }: { report: ScanReport }) {
  const title = report.token_symbol ? `$${report.token_symbol}` : shortAddress(report.mint);

  return (
    <div className="report">
      <section className={`panel verdict ${report.overall.toLowerCase()}`}>
        <div className="verdict-top">
          <div>
            <h2>
              {title} {report.token_name && <small>{report.token_name}</small>}
            </h2>
            <a className="mono" href={explorerUrl("token", report.mint)} target="_blank" rel="noreferrer">
              {report.mint}
            </a>
          </div>
          <span className="badge">{OVERALL_TEXT[report.overall]}</span>
        </div>
        <p className="reason">{report.main_reason}</p>
        <p className="muted small">Snapshot taken {timeOnly(report.generated_at)}. Not financial advice.</p>
      </section>

      <ExitCard report={report} />

      <section className="panel">
        <h3>Findings</h3>
        <ul className="findings">
          {report.findings.map((f) => (
            <FindingRow key={f.id} f={f} />
          ))}
        </ul>
      </section>

      <div className="two-col">
        <HoldersCard report={report} />
        <section className="panel">
          <h3>Not checked in this version</h3>
          <ul className="plain">
            {report.not_checked.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          {report.social_link && (
            <>
              <h3 className="mt">Context you added</h3>
              <p className="small">
                <a href={report.social_link} target="_blank" rel="noreferrer">
                  {report.social_link}
                </a>
                <br />
                <span className="muted">Shown for reference. This link is not analyzed.</span>
              </p>
            </>
          )}
        </section>
      </div>

      <SourcesCard report={report} />
    </div>
  );
}

function ExitCard({ report }: { report: ScanReport }) {
  const exit = report.exit;
  const pool = report.pool;
  return (
    <section className="panel exit">
      <div className="exit-main">
        <div>
          <span className="label">You put in</span>
          <strong>{sol(exit?.sol_in ?? null)}</strong>
        </div>
        <span className="arrow">→</span>
        <div>
          <span className="label">You'd get back</span>
          <strong className={exit?.sol_back == null ? "muted" : undefined}>{sol(exit?.sol_back ?? null)}</strong>
        </div>
        <div>
          <span className="label">Round-trip cost</span>
          <strong className={(exit?.round_trip_cost_pct ?? 0) >= 10 ? "bad" : "good"}>{pct(exit?.round_trip_cost_pct ?? null)}</strong>
        </div>
        <div>
          <span className="label">Tokens received</span>
          <strong>{compact(exit?.tokens_out ?? null)}</strong>
        </div>
      </div>
      {exit && (
        <p className="small muted">
          Method: {exit.method}. Quotes: {sol(exit.quote_sol_back)} · Pool simulation: {sol(exit.simulated_sol_back)} · Price impact
          buy {pct(exit.buy_price_impact_pct, 2)} / sell {pct(exit.sell_price_impact_pct, 2)}
          {exit.route.length > 0 && <> · Route: {exit.route.join(" → ")}</>}
          <br />
          {exit.fees_note}
        </p>
      )}
      {pool && (
        <p className="small">
          Pool:{" "}
          <a href={explorerUrl("pool", pool.address)} target="_blank" rel="noreferrer">
            {pool.dex} {pool.labels.join(" ")} {shortAddress(pool.address)}
          </a>{" "}
          · Liquidity {usd(pool.liquidity_usd)} · {report.pool_note}
        </p>
      )}
      {!pool && <p className="small muted">{report.pool_note}</p>}
    </section>
  );
}

function FindingRow({ f }: { f: FindingOut }) {
  return (
    <li className={`finding ${f.status}`}>
      <span className="icon" aria-label={f.status}>
        {STATUS_ICON[f.status]}
      </span>
      <div className="body">
        <div className="finding-head">
          <strong>{f.title}</strong>
          {f.severity !== "none" && f.status !== "ok" && <span className={`tag sev-${f.severity}`}>{f.severity}</span>}
          <span className={`tag cert-${f.certainty}`}>{f.certainty}</span>
        </div>
        <p>{f.explanation}</p>
        {f.evidence.length > 0 && (
          <div className="evidence">
            {f.evidence.map((e) => (
              <a key={`${e.label}-${e.address}`} href={explorerUrl(e.kind, e.address)} target="_blank" rel="noreferrer">
                {e.label}: <span className="mono">{shortAddress(e.address)}</span>
              </a>
            ))}
          </div>
        )}
        <span className="source">Source: {f.source}</span>
      </div>
    </li>
  );
}

function HoldersCard({ report }: { report: ScanReport }) {
  return (
    <section className="panel">
      <h3>Largest holders</h3>
      {report.holders.length === 0 ? (
        <p className="muted small">Holder data unavailable.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Owner</th>
              <th>Type</th>
              <th className="num">Supply</th>
            </tr>
          </thead>
          <tbody>
            {report.holders.slice(0, 10).map((h) => (
              <tr key={h.token_account} className={h.label !== "wallet" ? "muted" : undefined}>
                <td>
                  <a className="mono" href={explorerUrl("account", h.owner)} target="_blank" rel="noreferrer">
                    {shortAddress(h.owner)}
                  </a>
                </td>
                <td>{h.label}</td>
                <td className="num">{pct(h.pct_of_supply, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function SourcesCard({ report }: { report: ScanReport }) {
  return (
    <section className="panel">
      <h3>Data freshness</h3>
      <table>
        <tbody>
          {report.sources.map((s) => (
            <tr key={s.name}>
              <td>
                <span className={s.ok ? "dot ok" : "dot fail"} /> {s.name}
              </td>
              <td className="mono small">{timeOnly(s.fetched_at)}</td>
              <td className="small muted">{s.ok ? s.detail || "ok" : s.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
