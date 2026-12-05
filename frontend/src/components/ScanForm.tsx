import { useState, type FormEvent } from "react";
import type { ScanRequest } from "../api/contract.gen";

interface Props {
  onScan: (req: ScanRequest) => void;
  loading: boolean;
}

const PRESETS = [0.1, 0.5, 1, 2];

export function ScanForm({ onScan, loading }: Props) {
  const [mint, setMint] = useState("");
  const [solAmount, setSolAmount] = useState("0.5");
  const [poolLink, setPoolLink] = useState("");
  const [socialLink, setSocialLink] = useState("");
  const [showOptional, setShowOptional] = useState(false);

  function submit(e: FormEvent) {
    e.preventDefault();
    onScan({
      mint: mint.trim(),
      sol_amount: Number(solAmount),
      pool_link: poolLink.trim() || null,
      social_link: socialLink.trim() || null,
    });
  }

  const amount = Number(solAmount);
  const valid = mint.trim().length >= 32 && amount > 0 && amount <= 1000;

  return (
    <form className="scan-form panel" onSubmit={submit}>
      <div className="row">
        <label className="field grow">
          <span>Token mint address</span>
          <input
            value={mint}
            onChange={(e) => setMint(e.target.value)}
            placeholder="Paste the mint address from Axiom"
            spellCheck={false}
            autoComplete="off"
          />
        </label>
        <label className="field amount">
          <span>Planned buy</span>
          <div className="input-unit">
            <input
              type="number"
              min={0}
              max={1000}
              step="any"
              value={solAmount}
              onChange={(e) => setSolAmount(e.target.value)}
            />
            <em>SOL</em>
          </div>
        </label>
        <button type="submit" disabled={!valid || loading}>
          {loading ? "Scanning…" : "Analyze"}
        </button>
      </div>

      <div className="presets">
        {PRESETS.map((p) => (
          <button type="button" key={p} className={amount === p ? "chip active" : "chip"} onClick={() => setSolAmount(String(p))}>
            {p} SOL
          </button>
        ))}
        <button type="button" className="link" onClick={() => setShowOptional((v) => !v)}>
          {showOptional ? "Hide optional links" : "+ Add pool or social link"}
        </button>
      </div>

      {showOptional && (
        <div className="row">
          <label className="field grow">
            <span>Pool link (optional)</span>
            <input value={poolLink} onChange={(e) => setPoolLink(e.target.value)} placeholder="Axiom or DexScreener pool link" />
          </label>
          <label className="field grow">
            <span>Where you found it (optional)</span>
            <input value={socialLink} onChange={(e) => setSocialLink(e.target.value)} placeholder="Launch post or influencer link" />
          </label>
        </div>
      )}
    </form>
  );
}
