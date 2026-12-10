const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const hosts = [new URL('http://api-old:8080'), new URL('http://api-patched:8080')];
const secret = 'synthetic-signing-key-do-not-use-for-real';
const run = crypto.randomBytes(12).toString('hex');
const tenants = [`rollback-a-${run}`, `rollback-b-${run}`];
function token(tenant) {
  const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const value = `${encode({alg:'HS256',typ:'JWT'})}.${encode({sub:'synthetic-user',iss:'synthetic',aud:'synthetic',exp:Math.floor(Date.now()/1000)+600,tenant_id:tenant,membership_id:`member-${tenant}`,tenant_role:'Owner'})}`;
  return `${value}.${crypto.createHmac('sha256',secret).update(value).digest('base64url')}`;
}
async function request(index, method, tenant, body) {
  const url = new URL('/api/proceedings', hosts[index]);
  if (!['api-old','api-patched'].includes(url.hostname) || url.port !== '8080') throw Error('Only synthetic isolated APIs are allowed');
  const response = await fetch(url, {method,headers:{authorization:`Bearer ${token(tenant)}`,'content-type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
  return {status:response.status,body:await response.json()};
}
(async () => {
  const base={name:'Procedimento sintético – avaliação',category:'Teste',targetArea:'Teste',durationMinutes:30,sessionPrice:1234.56,sessionCount:1,recoveryTime:'Nenhum',description:'Teste isolado',active:true};
  const first=await request(0,'POST',tenants[0],{...base,code:'SYNTHETIC-BEFORE'});
  assert.equal(first.status,201);
  const afterUpgrade=await request(1,'GET',tenants[0]);
  assert.equal(afterUpgrade.status,200);
  assert.equal(afterUpgrade.body.length,1);
  assert.equal(afterUpgrade.body[0].id,first.body.id);
  assert.equal(afterUpgrade.body[0].sessionPrice,1234.56);
  const second=await request(1,'POST',tenants[0],{...base,code:'SYNTHETIC-AFTER',sessionPrice:99.99});
  assert.equal(second.status,201);
  const afterRollback=await request(0,'GET',tenants[0]);
  assert.equal(afterRollback.status,200);
  assert.deepEqual(new Set(afterRollback.body.map(x=>x.id)),new Set([first.body.id,second.body.id]));
  assert.equal(afterRollback.body.find(x=>x.id===second.body.id).sessionPrice,99.99);
  for (const index of [0,1]) {
    const isolated=await request(index,'GET',tenants[1]);
    assert.equal(isolated.status,200);
    assert.equal(isolated.body.length,0);
  }
  console.log('PASS synthetic forward and rollback compatibility with tenant isolation');
})().catch(error=>{console.error(error.message);process.exitCode=1});
