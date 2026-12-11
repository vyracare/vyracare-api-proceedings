const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const base = new URL(process.env.PILOT_API_URL || 'http://127.0.0.1:5098');
if (base.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(base.hostname) || base.port !== '5098' || base.pathname !== '/') throw new Error('Somente API local isolada na porta 5098');
const key = 'synthetic-signing-key-do-not-use-for-real';
function token(tenant) {
  const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const content = `${encode({alg:'HS256',typ:'JWT'})}.${encode({sub:'synthetic-user',iss:'synthetic',aud:'synthetic',exp:Math.floor(Date.now()/1000)+600,tenant_id:tenant,membership_id:`member-${tenant}`,tenant_role:'Owner'})}`;
  return `${content}.${crypto.createHmac('sha256',key).update(content).digest('base64url')}`;
}
async function request(method, tenant, body) {
  const response = await fetch(new URL('/api/proceedings',base), {method,headers:{authorization:`Bearer ${token(tenant)}`,'content-type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
  const text = await response.text();
  return {status:response.status,body:text?JSON.parse(text):null};
}
(async()=>{
  const run=crypto.randomBytes(8).toString('hex');
  const tenants=[`parallel-a-${run}`,`parallel-b-${run}`];
  const body={name:'Procedimento sintetico',category:'Teste',targetArea:'Teste',durationMinutes:30,sessionPrice:1234.56,sessionCount:1,recoveryTime:'Nenhum',description:'Teste isolado',active:true};
  const created=await Promise.all(tenants.flatMap((tenant,group)=>Array.from({length:10},(_,index)=>request('POST',tenant,{...body,code:`GROUP-${group}-${index}`}))));
  created.forEach(result=>assert.equal(result.status,201));
  const lists=await Promise.all(tenants.map(tenant=>request('GET',tenant)));
  lists.forEach((result,group)=>{assert.equal(result.status,200);assert.equal(result.body.length,10);assert.equal(new Set(result.body.map(item=>item.id)).size,10);assert.ok(result.body.every(item=>item.code.startsWith(`GROUP-${group}-`) && item.sessionPrice===1234.56));});
  console.log('PASS Kestrel/Mongo: 20 criacoes simultaneas e isolamento de duas empresas');
})().catch(error=>{console.error(error.message);process.exitCode=1});
