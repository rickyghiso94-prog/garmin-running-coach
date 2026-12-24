/**
 * Banda del target (passo o FC) con un indicatore del valore eseguito.
 * Per il passo l'asse va da lento (sinistra) a veloce (destra).
 */
export function TargetBand({ low, high, actual, ok }: { low: number; high: number; actual: number | null; ok: boolean }) {
  const lo = Math.min(low, high);
  const hi = Math.max(low, high);
  const span = hi - lo || hi * 0.05;
  const min = lo - span * 1.2;
  const max = hi + span * 1.2;
  const pos = (v: number) => Math.max(0, Math.min(100, ((v - min) / (max - min)) * 100));
  return (
    <div className="band">
      <div className="band-track" />
      <div className="band-target" style={{ left: `${pos(lo)}%`, width: `${pos(hi) - pos(lo)}%` }} />
      {actual != null && <div className={`band-marker ${ok ? "ok" : "off"}`} style={{ left: `${pos(actual)}%` }} />}
    </div>
  );
}
