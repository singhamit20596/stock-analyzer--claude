import { test } from "node:test";
import assert from "node:assert/strict";
import { relay, relayKey } from "../lib/relay.ts";

const KEY = "test-data-key";
const ok = (async () => new Response('{"data":1}', { status: 200 })) as typeof fetch;
const req = (url: string, key?: string, method = "GET") =>
  new Request(`https://x/api/relay/nasdaq?url=${encodeURIComponent(url)}`,
    { method, headers: key ? { "x-relay-key": key } : {} });
const good = "https://api.nasdaq.com/api/quote/AAPL/historical?assetclass=stocks";

test("relays Nasdaq quote data for the right key", async () => {
  const r = await relay(req(good, relayKey(KEY)), KEY, ok);
  assert.equal(r.status, 200);
  assert.equal(await r.text(), '{"data":1}');
});

test("refuses a missing or wrong key, and no DATA_KEY", async () => {
  assert.equal((await relay(req(good), KEY, ok)).status, 401);
  assert.equal((await relay(req(good, relayKey("other")), KEY, ok)).status, 401);
  assert.equal((await relay(req(good, relayKey("")), "", ok)).status, 401);
});

test("relays nothing but Nasdaq quote/company endpoints", async () => {
  const k = relayKey(KEY);
  for (const url of ["https://evil.com/api/quote/x", "http://api.nasdaq.com/api/quote/x",
                     "https://api.nasdaq.com/other", "https://api.nasdaq.com.evil.com/api/quote/x", "nonsense"]) {
    assert.equal((await relay(req(url, k), KEY, ok)).status, 400, url);
  }
  assert.equal((await relay(req(good, k, "POST"), KEY, ok)).status, 405);
});

test("a Nasdaq timeout becomes 504", async () => {
  const fail = (async () => { throw new Error("timeout"); }) as typeof fetch;
  assert.equal((await relay(req(good, relayKey(KEY)), KEY, fail)).status, 504);
});
