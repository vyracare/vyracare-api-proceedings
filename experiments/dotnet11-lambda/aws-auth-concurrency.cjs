'use strict';

// Read-only synthetic traffic to an isolated API Gateway and Lambda pilot.
const assert = require('node:assert/strict');
const cp = require('node:child_process');
const crypto = require('node:crypto');

const [apiId, functionName] = process.argv.slice(2);
if (!/^[a-z0-9]{10}$/.test(apiId || '') || !/^vyracare-dotnet11-parallel-[a-f0-9]{12}$/.test(functionName || '')) {
  throw new Error('Expected an isolated pilot API ID and function name');
}
const aws = process.platform === 'win32' ? 'aws.exe' : 'aws';
const call = args => JSON.parse(cp.execFileSync(aws, [...args, '--region', 'us-east-1', '--output', 'json'], { encoding: 'utf8', stdio: 'pipe' }));
const api = call(['apigatewayv2', 'get-api', '--api-id', apiId]);
const lambda = call(['lambda', 'get-function-configuration', '--function-name', functionName]);
const integrations = call(['apigatewayv2', 'get-integrations', '--api-id', apiId]).Items || [];
const vars = lambda.Environment?.Variables || {};
if (api.Name !== functionName || api.ApiEndpoint !== `https://${apiId}.execute-api.us-east-1.amazonaws.com` ||
    lambda.FunctionName !== functionName || lambda.Runtime !== 'provided.al2023' ||
    lambda.VpcConfig?.VpcId || vars.Jwt__Issuer !== 'synthetic' || vars.Jwt__Audience !== 'synthetic' ||
    vars.Jwt__Key !== 'synthetic-signing-key-do-not-use-for-real' || vars.Mongo__ConnectionString !== 'mongodb://127.0.0.1:27017' ||
    integrations.length !== 1 || integrations[0].IntegrationUri !== lambda.FunctionArn) {
  throw new Error('Resources do not match the isolated synthetic pilot');
}
const encode = value => Buffer.from(JSON.stringify(value)).toString('base64url');
function token(withTenant) {
  const claims = { sub: 'synthetic-user', iss: 'synthetic', aud: 'synthetic', exp: Math.floor(Date.now() / 1000) + 600 };
  if (withTenant) Object.assign(claims, { tenant_id: 'synthetic-company', membership_id: 'synthetic-member', tenant_role: 'Owner' });
  const body = `${encode({ alg: 'HS256', typ: 'JWT' })}.${encode(claims)}`;
  return `${body}.${crypto.createHmac('sha256', vars.Jwt__Key).update(body).digest('base64url')}`;
}
async function request(kind) {
  const options = { signal: AbortSignal.timeout(30000), headers: {} };
  let expected;
  if (kind === 'anonymous') expected = 401;
  else if (kind === 'invalid') { expected = 401; options.headers.authorization = 'Bearer invalid'; }
  else if (kind === 'tenantless') { expected = 403; options.headers.authorization = `Bearer ${token(false)}`; }
  else {
    expected = 400;
    options.method = 'POST';
    options.headers.authorization = `Bearer ${token(true)}`;
    options.headers['content-type'] = 'application/json';
    options.body = JSON.stringify({ name: '', category: 'Teste', code: 'PILOT' });
  }
  const response = await fetch(`${api.ApiEndpoint}/api/proceedings`, options);
  await response.arrayBuffer();
  assert.equal(response.status, expected, `${kind} status`);
}
(async () => {
  let ready = false;
  for (let attempt = 0; attempt < 10; attempt++) {
    try {
      const response = await fetch(`${api.ApiEndpoint}/health`, { signal: AbortSignal.timeout(15000) });
      await response.arrayBuffer();
      if (response.status === 200) { ready = true; break; }
    } catch { /* Wait for the temporary integration to become available. */ }
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  if (!ready) throw new Error('Synthetic pilot health endpoint did not become ready');
  const types = ['anonymous', 'invalid', 'tenantless', 'invalid-payload'];
  await Promise.all(types.flatMap(kind => Array.from({ length: 5 }, () => request(kind))));
  console.log('PASS: 20 requisicoes simultaneas de autenticacao e validacao sinteticas');
})().catch(error => { console.error(error.message); process.exitCode = 1; });
