import { inflateSync } from 'node:zlib'

// Inspect the actual PDF content streams produced by jsPDF.
export function pdfContent(bytes) {
  const raw = Buffer.from(bytes).toString('latin1')
  const streams = []
  for (const match of raw.matchAll(/stream\r?\n([\s\S]*?)\r?\nendstream/g)) {
    const data = Buffer.from(match[1], 'latin1')
    try { streams.push(inflateSync(data).toString('latin1')) }
    catch { streams.push(match[1]) }
  }
  return { raw, text:streams.join('\n') }
}
