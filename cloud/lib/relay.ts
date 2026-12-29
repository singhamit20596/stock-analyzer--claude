// Fetches Nasdaq data on the laptop's behalf.
//
// Some home connections (seen on Airtel) can't reach nasdaq.com at all, so the
// laptop app has no US price history. Netlify's servers can, so the laptop
// asks here instead. Only the laptop can use it: it must send a key derived
// from DATA_KEY, which only the laptop and this site hold. Only Nasdaq's own
// quote and company endpoints are relayed, so this is no general proxy.
import { createHmac, timingSafeEqual } from "node:crypto";
import { NASDAQ_HEADERS } from "./market.ts";

export const RELAY_PATH = "/api/relay/nasdaq";
const ALLOWED_HOST = "api.nasdaq.com";
const ALLOWED_PREFIXES = ["/api/quote/", "/api/company/"];
const TIMEOUT = 20_000;

/** Must match backend/services/nasdaq_relay.py. */
export const relayKey = (dataKey: string) =>
  createHmac("sha256", dataKey).update("nasdaq-relay-v1").digest("hex");

function sameKey(given: string, expected: string) {
  const a = Buffer.from(given), b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

const reply = (status: number, body: string) =>
  new Response(body, { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });

export async function relay(req: Request, dataKey: string, fetcher: typeof fetch = fetch): Promise<Response> {
  if (req.method !== "GET") return reply(405, '{"detail":"GET only."}');
  if (!dataKey || !sameKey(req.headers.get("x-relay-key") ?? "", relayKey(dataKey))) {
    return reply(401, '{"detail":"Not allowed."}');
  }
  let target: URL;
  try {
    target = new URL(new URL(req.url).searchParams.get("url") ?? "");
  } catch {
    return reply(400, '{"detail":"Bad url."}');
  }
  if (target.protocol !== "https:" || target.hostname !== ALLOWED_HOST ||
      !ALLOWED_PREFIXES.some((p) => target.pathname.startsWith(p))) {
    return reply(400, '{"detail":"Only Nasdaq quote and company data is relayed."}');
  }
  try {
    const response = await fetcher(target.toString(), {
      headers: NASDAQ_HEADERS, redirect: "follow", signal: AbortSignal.timeout(TIMEOUT),
    });
    return reply(response.status, await response.text());
  } catch {
    return reply(504, '{"detail":"Nasdaq did not answer."}');
  }
}
