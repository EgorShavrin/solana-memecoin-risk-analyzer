import type { EvidenceOut } from "../api/contract.gen";

export function shortAddress(address: string): string {
  return address.length > 12 ? `${address.slice(0, 4)}…${address.slice(-4)}` : address;
}

/** Solscan link for a piece of evidence, so every claim can be checked by hand. */
export function explorerUrl(kind: EvidenceOut["kind"], address: string): string {
  const path = kind === "token" ? "token" : kind === "tx" ? "tx" : "account";
  return `https://solscan.io/${path}/${address}`;
}

export function sol(value: number | null | undefined, digits = 4): string {
  return value === null || value === undefined ? "—" : `${Number(value.toPrecision(digits))} SOL`;
}

export function pct(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined ? "—" : `${value.toFixed(digits)}%`;
}

export function usd(value: number | null | undefined): string {
  return value === null || value === undefined
    ? "—"
    : new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
}

export function compact(value: number | null | undefined): string {
  return value === null || value === undefined
    ? "—"
    : new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 }).format(value);
}

export function timeOnly(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
