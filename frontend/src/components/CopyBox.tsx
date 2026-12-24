import { useState } from "react";
import { IconCheck, IconCopy } from "./Icons";

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Fallback per contesti in cui la Clipboard API non è disponibile
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  }
}

/** Testo Markdown in sola lettura con pulsante "Copia". */
export function CopyBox({ text, label = "Copia", maxHeight = 420, extra }: {
  text: string; label?: string; maxHeight?: number; extra?: React.ReactNode;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="copybox">
      <div className="actions">
      <button className={`btn ${copied ? "done" : "primary"}`} onClick={async () => {
        if (await copyText(text)) {
          setCopied(true);
          setTimeout(() => setCopied(false), 2000);
        }
      }}>
        {copied ? <IconCheck /> : <IconCopy />} {copied ? "Copiato" : label}
      </button>
      {extra}
      </div>
      <pre style={{ maxHeight }}>{text}</pre>
    </div>
  );
}
