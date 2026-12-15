const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const phase = process.argv[2], secret = 'synthetic-signing-key-do-not-use-for-real';
const statePath = '/evidence/rie-recovery.json';
function token(tenant) {
  const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const input = `${encode({alg:'HS256',typ:'JWT'})}.${encode({sub:'synthetic-user',iss:'synthetic',aud:'synthetic',exp:Math.floor(Date.now()/1000)+600,tenant_id:tenant,membership_id:`member-${tenant}`,tenant_role:'Owner'})}`;
  return `${input}.${crypto.createHmac('sha256',secret).update(input).digest('base64url')}`;
}
async function invoke(host,method,path,tenant,body) {
  if (!['rie-old','rie-candidate'].includes(host) || !(path === '/health' || path.startsWith('/api/proceedings'))) throw Error('Only isolated synthetic services');
  const headers={host:'localhost','content-type':'application/json'};
  if (tenant) headers.authorization=`Bearer ${token(tenant)}`;
  const event={version:'2.0',routeKey:`${method} ${path}`,rawPath:path,rawQueryString:'',headers,
    requestContext:{http:{method,path,protocol:'HTTP/1.1',sourceIp:'127.0.0.1'}},isBase64Encoded:false};
  if (body) event.body=JSON.stringify(body);
  const response=await fetch(`http://${host}:8080/2015-03-31/functions/function/invocations`,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(event),signal:AbortSignal.timeout(30000)});
  assert.equal(response.status,200);
  const result=await response.json();
  return {status:result.statusCode,body:result.body ? JSON.parse(result.body) : null};
}
(async()=>{
  if (phase==='prepare') {
    for (const host of ['rie-old','rie-candidate']) {
      let ready=false;
      for (let attempt=0;attempt<30;attempt++) {
        try { if ((await invoke(host,'GET','/health')).status===200) { ready=true; break; } }
        catch { await new Promise(resolve=>setTimeout(resolve,1000)); }
      }
      assert.ok(ready, `${host} did not become ready`);
    }
    const run=crypto.randomBytes(12).toString('hex'), tenant=`rie-a-${run}`, other=`rie-b-${run}`;
    const data={name:'Synthetic RIE recovery',category:'Test',code:`RIE-${run}`,targetArea:'Test',durationMinutes:30,sessionPrice:99.99,sessionCount:1,recoveryTime:'None',description:'Synthetic',active:true};
    const created=await invoke('rie-candidate','POST','/api/proceedings',tenant,data);
    assert.equal(created.status,201); assert.ok(created.body.id);
    fs.writeFileSync(statePath,JSON.stringify({tenant,other,id:created.body.id}));
    console.log('Candidate Lambda emulator created synthetic record.');
  } else if (phase==='verify') {
    const {tenant,other,id}=JSON.parse(fs.readFileSync(statePath,'utf8'));
    const own=await invoke('rie-old','GET',`/api/proceedings/${id}`,tenant);
    assert.equal(own.status,200); assert.equal(own.body.id,id); assert.equal(own.body.sessionPrice,99.99);
    assert.equal((await invoke('rie-old','GET',`/api/proceedings/${id}`,other)).status,404);
    console.log('Baseline Lambda emulator read candidate data after candidate stopped; other tenant denied.');
  } else throw Error('Expected prepare or verify');
})().catch(error=>{console.error(error.message);process.exitCode=1;});
