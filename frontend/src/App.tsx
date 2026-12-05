import { useState } from "react";
import { scanToken } from "./api/client";
import type { ScanReport, ScanRequest } from "./api/contract.gen";
import { Report } from "./components/Report";
import { ScanForm } from "./components/ScanForm";

export default function App() {
  const [report, setReport] = useState<ScanReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleScan(req: ScanRequest) {
    setLoading(true);
    setError(null);
    try {
      setReport(await scanToken(req));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app">
      <header>
        <h1>Solana Memecoin Risk Analyzer</h1>
        <p className="muted">
          Rug-pull warning signs, who controls supply and liquidity, and what it costs to exit at your trade size. Every finding links to
          the on-chain evidence.
        </p>
      </header>

      <ScanForm onScan={handleScan} loading={loading} />

      {error && (
        <div className="panel error" role="alert">
          {error}
        </div>
      )}
      {report && <Report report={report} />}

      <footer className="muted small">
        A snapshot of on-chain and market data. It can be wrong or out of date. Not financial advice.
      </footer>
    </div>
  );
}
