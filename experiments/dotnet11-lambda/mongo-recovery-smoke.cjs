'use strict';

// The workflow controls an isolated local Mongo container; no mutations here.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const base = new URL(process.env.PILOT_API_URL || 'http://127.0.0.1:5098');
if (base.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(base.hostname) ||
    base.port !== '5098' || base.pathname !== '/' || base.search || base.hash || base.username || base.password) {
  throw new Error('Somente API local isolada na porta 5098');
}
const mode = process.argv[2];
if (!['available', 'unavailable'].includes(mode)) throw new Error('Modo invalido');
const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
const payload = `${encode({alg:'HS256',typ:'JWT'})}.${encode({sub:'synthetic-user',iss:'synthetic',aud:'synthetic',exp:Math.floor(Date.now()/1000)+600,tenant_id:'mongo-recovery-synthetic',membership_id:'synthetic-member',tenant_role:'Owner'})}`;
const signature = crypto.createHmac('sha256', 'synthetic-signing-key-do-not-use-for-real').update(payload).digest('base64url');

(async () => {
  const response = await fetch(new URL('/api/proceedings', base), {
    headers: {authorization: `Bearer ${payload}.${signature}`}, signal: AbortSignal.timeout(20000)
  });
  await response.arrayBuffer();
  if (mode === 'available') assert.equal(response.status, 200);
  else assert.ok(response.status >= 500 && response.status < 600, `Expected server error, got ${response.status}`);
  console.log(`PASS Mongo ${mode}: HTTP ${response.status}`);
})().catch(error => { console.error(error.message); process.exitCode = 1; });
