// Synthetic data compatibility after actually stopping the candidate container.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const phase = process.argv[2];
const secret = 'synthetic-signing-key-do-not-use-for-real';
const statePath = '/evidence/stop-recovery.json';
function token(tenant) {
  const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const input = `${encode({alg:'HS256',typ:'JWT'})}.${encode({sub:'synthetic-user',iss:'synthetic',aud:'synthetic',exp:Math.floor(Date.now()/1000)+600,tenant_id:tenant,membership_id:`member-${tenant}`,tenant_role:'Owner'})}`;
  return `${input}.${crypto.createHmac('sha256',secret).update(input).digest('base64url')}`;
}
async function request(host, method, path, tenant, body) {
  if (!['api-old','api-patched'].includes(host) || !path.startsWith('/api/proceedings')) throw Error('Only synthetic isolated APIs are allowed');
  const response = await fetch(`http://${host}:8080${path}`, {method,headers:{authorization:`Bearer ${token(tenant)}`,'content-type':'application/json'},
    ...(body ? {body:JSON.stringify(body)} : {}),signal:AbortSignal.timeout(5000)});
  const text = await response.text();
  return {status:response.status,body:text ? JSON.parse(text) : null};
}
(async()=>{
  if (phase === 'prepare') {
    const run=crypto.randomBytes(12).toString('hex'), tenant=`stop-a-${run}`, other=`stop-b-${run}`;
    const data={name:'Synthetic rollback',category:'Test',code:`STOP-${run}`,targetArea:'Test',durationMinutes:30,
      sessionPrice:99.99,sessionCount:1,recoveryTime:'None',description:'Synthetic',active:true};
    const created=await request('api-patched','POST','/api/proceedings',tenant,data);
    assert.equal(created.status,201); assert.ok(created.body.id);
    fs.writeFileSync(statePath,JSON.stringify({tenant,other,id:created.body.id}));
    console.log('Candidate created a synthetic record before stop.');
  } else if (phase === 'verify') {
    const {tenant,other,id}=JSON.parse(fs.readFileSync(statePath,'utf8'));
    const own=await request('api-old','GET',`/api/proceedings/${id}`,tenant);
    assert.equal(own.status,200); assert.equal(own.body.id,id); assert.equal(own.body.sessionPrice,99.99);
    assert.equal((await request('api-old','GET',`/api/proceedings/${id}`,other)).status,404);
    console.log('Baseline recovered candidate data after candidate stopped; other tenant received 404.');
  } else throw Error('Expected prepare or verify');
})().catch(error=>{console.error(error.message);process.exitCode=1;});
