const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const key = 'synthetic-signing-key-do-not-use-for-real';
const url = process.env.PILOT_LAMBDA_URL || 'http://127.0.0.1:5096/2015-03-31/functions/function/invocations';
const target = new URL(url);
if (target.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(target.hostname) || target.pathname !== '/2015-03-31/functions/function/invocations') {
  throw new Error('O teste aceita apenas um emulador local.');
}
function token(tenant) {
  const b64 = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const payload = { sub: 'synthetic-user', iss: 'synthetic', aud: 'synthetic', exp: Math.floor(Date.now()/1000)+600 };
  if (tenant) Object.assign(payload,{tenant_id:tenant,membership_id:`member-${tenant}`,tenant_role:'Owner'});
  const value = `${b64({alg:'HS256',typ:'JWT'})}.${b64(payload)}`;
  return `${value}.${crypto.createHmac('sha256',key).update(value).digest('base64url')}`;
}
async function invoke(method,path,credential,body) {
  const headers={host:'localhost','content-type':'application/json'};
  if(credential) headers.authorization=`Bearer ${credential}`;
  const event={version:'2.0',routeKey:`${method} ${path}`,rawPath:path,rawQueryString:'',headers,requestContext:{http:{method,path,protocol:'HTTP/1.1',sourceIp:'127.0.0.1',userAgent:'pilot'}},isBase64Encoded:false};
  if(body) event.body=JSON.stringify(body);
  const response=await fetch(url,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(event)});
  assert.equal(response.status,200,'Lambda emulator HTTP status');
  return response.json();
}
(async()=>{
  const run = crypto.randomBytes(8).toString('hex');
  const tenantA = `tenant-a-${run}`;
  const tenantB = `tenant-b-${run}`;
  assert.equal((await invoke('GET','/health')).statusCode,200);
  assert.equal((await invoke('GET','/api/proceedings')).statusCode,401);
  assert.equal((await invoke('GET','/api/proceedings',token())).statusCode,403);
  const body={name:'Procedimento sintético – avaliação',category:'Teste',code:'PILOT-1',targetArea:'Teste',durationMinutes:30,sessionPrice:1234.56,sessionCount:1,recoveryTime:'Nenhum',description:'Somente teste isolado',active:true};
  const created=await invoke('POST','/api/proceedings',token(tenantA),body);
  assert.equal(created.statusCode,201,`Create status: ${created.statusCode} ${created.body}`);
  const a=await invoke('GET','/api/proceedings',token(tenantA));
  const b=await invoke('GET','/api/proceedings',token(tenantB));
  assert.equal(a.statusCode,200);assert.equal(b.statusCode,200);
  const records=JSON.parse(a.body);
  assert.equal(records.length,1);assert.equal(JSON.parse(b.body).length,0);
  const item=records[0];
  assert.equal(item.name,body.name);
  assert.equal(item.sessionPrice,1234.56);
  assert.match(item.createdAt,/Z$/);
  assert.ok(!Number.isNaN(Date.parse(item.createdAt)));
  assert.match(item.updatedAt,/Z$/);
  assert.equal((await invoke('GET',`/api/proceedings/${item.id}`,token(tenantA))).statusCode,200);
  assert.equal((await invoke('GET',`/api/proceedings/${item.id}`,token(tenantB))).statusCode,404);
  const invalid=await invoke('POST','/api/proceedings',token(tenantA),{...body,name:''});
  assert.equal(invalid.statusCode,400);
  const amounts=[0.01,99.99,999999.99];
  for (const [index,amount] of amounts.entries()) {
    const result=await invoke('POST','/api/proceedings',token(tenantA),{...body,code:`AMOUNT-${index}`,sessionPrice:amount});
    assert.equal(result.statusCode,201);
  }
  const after=await invoke('GET','/api/proceedings',token(tenantA));
  assert.equal(after.statusCode,200);
  const stored=JSON.parse(after.body);
  assert.equal(stored.length,4);
  amounts.forEach((amount,index)=>assert.equal(stored.find(record=>record.code===`AMOUNT-${index}`)?.sessionPrice,amount));
  const otherAfter=await invoke('GET','/api/proceedings',token(tenantB));
  assert.equal(otherAfter.statusCode,200);
  assert.equal(JSON.parse(otherAfter.body).length,0);
  console.log('PASS Lambda emulator: autorizacao, isolamento, validacao, valores decimais e datas UTC');
})().catch(error=>{console.error(error.message);process.exitCode=1});
