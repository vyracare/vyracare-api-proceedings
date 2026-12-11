param([Parameter(Mandatory = $true)][string]$ZipPath, [switch]$ValidateOnly)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $ZipPath -PathType Leaf)) { throw 'Pilot ZIP not found' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $ZipPath).Path)
try {
  $settings = @($archive.Entries | Where-Object FullName -eq 'appsettings.json')
  $bootstrap = @($archive.Entries | Where-Object FullName -eq 'bootstrap')
  $otherSettings = @($archive.Entries | Where-Object { $_.FullName -match '(^|/)appsettings\..+\.json$' })
  if ($settings.Count -ne 1 -or $bootstrap.Count -ne 1 -or $otherSettings.Count -ne 0) { throw 'Unexpected pilot ZIP contents' }
  $reader = [IO.StreamReader]::new($settings[0].Open())
  try { $config = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
  if ($config.Jwt.Issuer -ne 'synthetic' -or $config.Jwt.Audience -ne 'synthetic' -or $config.Mongo.Database -ne 'synthetic' -or $config.Jwt.Key -or $config.Mongo.ConnectionString) { throw 'Pilot ZIP configuration must be synthetic' }
} finally { $archive.Dispose() }
if ($ValidateOnly) { Write-Output 'Synthetic pilot ZIP precheck passed'; return }
$region = 'us-east-1'
$name = 'vyracare-dotnet11-parallel-' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$work = Join-Path $env:TEMP $name
New-Item -ItemType Directory -Path $work | Out-Null
$stateFile = Join-Path $work 'resources.json'
$state = @{ name = $name; apiId = $null; region = $region }
[IO.File]::WriteAllText($stateFile, ($state | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
$apiId = $null; $roleCreated = $false; $bucketCreated = $false; $functionCreated = $false; $logCreated = $false

function Invoke-Aws([string[]]$Arguments) {
  $oldPreference = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try { $output = & aws @Arguments 2>&1; $code = $LASTEXITCODE } finally { $ErrorActionPreference = $oldPreference }
  if ($code -ne 0) { throw "AWS command failed: $($Arguments[0]) $($Arguments[1]): $output" }
  return ($output -join "`n")
}
function Write-JsonFile([string]$File, $Value) {
  [IO.File]::WriteAllText($File, ($Value | ConvertTo-Json -Depth 8 -Compress), [Text.UTF8Encoding]::new($false))
}
function File-Uri([string]$File) { return 'file://' + $File.Replace('\', '/') }

try {
  Invoke-Aws @('s3api', 'create-bucket', '--bucket', $name, '--region', $region) | Out-Null; $bucketCreated = $true
  Invoke-Aws @('s3api', 'put-public-access-block', '--bucket', $name, '--public-access-block-configuration', 'BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true') | Out-Null
  Invoke-Aws @('s3', 'cp', $ZipPath, "s3://$name/pilot.zip", '--no-progress') | Out-Null
  $trustFile = Join-Path $work 'trust.json'
  Write-JsonFile $trustFile @{ Version = '2012-10-17'; Statement = @(@{ Effect = 'Allow'; Principal = @{ Service = 'lambda.amazonaws.com' }; Action = 'sts:AssumeRole' }) }
  $role = (Invoke-Aws @('iam', 'create-role', '--role-name', $name, '--assume-role-policy-document', (File-Uri $trustFile)) | ConvertFrom-Json).Role.Arn; $roleCreated = $true
  $account = (Invoke-Aws @('sts', 'get-caller-identity', '--query', 'Account', '--output', 'text')).Trim()
  if ($account -notmatch '^\d{12}$') { throw 'Unexpected AWS account' }
  $policyFile = Join-Path $work 'policy.json'
  Write-JsonFile $policyFile @{ Version = '2012-10-17'; Statement = @(@{ Effect = 'Allow'; Action = @('logs:CreateLogStream', 'logs:PutLogEvents'); Resource = "arn:aws:logs:${region}:${account}:log-group:/aws/lambda/${name}:*" }) }
  Invoke-Aws @('iam', 'put-role-policy', '--role-name', $name, '--policy-name', 'pilot-log-access', '--policy-document', (File-Uri $policyFile)) | Out-Null
  Invoke-Aws @('logs', 'create-log-group', '--log-group-name', "/aws/lambda/$name", '--region', $region) | Out-Null; $logCreated = $true
  $envFile = Join-Path $work 'environment.json'
  Write-JsonFile $envFile @{ Variables = @{ DOTNET_SYSTEM_GLOBALIZATION_APPLOCALICU = '67'; Jwt__Issuer = 'synthetic'; Jwt__Audience = 'synthetic'; Jwt__Key = 'synthetic-signing-key-do-not-use-for-real'; Mongo__Database = 'synthetic'; Mongo__ConnectionString = 'mongodb://127.0.0.1:27017' } }
  $function = $null
  for ($attempt = 0; $attempt -lt 6; $attempt++) {
    try { $function = Invoke-Aws @('lambda', 'create-function', '--function-name', $name, '--runtime', 'provided.al2023', '--role', $role, '--handler', 'unused', '--code', "S3Bucket=$name,S3Key=pilot.zip", '--timeout', '30', '--memory-size', '512', '--environment', (File-Uri $envFile), '--region', $region); break }
    catch { if ($attempt -eq 5 -or $_.Exception.Message -notmatch 'cannot be assumed') { throw }; Start-Sleep -Seconds 5 }
  }
  $functionCreated = $true; $arn = ($function | ConvertFrom-Json).FunctionArn
  Invoke-Aws @('lambda', 'wait', 'function-active-v2', '--function-name', $name, '--region', $region) | Out-Null
  $api = Invoke-Aws @('apigatewayv2', 'create-api', '--name', $name, '--protocol-type', 'HTTP', '--target', $arn, '--region', $region) | ConvertFrom-Json
  $apiId = $api.ApiId; $state.apiId = $apiId; Write-JsonFile $stateFile $state
  Invoke-Aws @('lambda', 'add-permission', '--function-name', $name, '--statement-id', 'gateway-pilot', '--action', 'lambda:InvokeFunction', '--principal', 'apigateway.amazonaws.com', '--source-arn', "arn:aws:execute-api:${region}:${account}:${apiId}/*", '--region', $region) | Out-Null
  & node (Join-Path $PSScriptRoot 'aws-auth-concurrency.cjs') $apiId $name
  if ($LASTEXITCODE -ne 0) { throw 'Synthetic concurrent requests failed' }
} finally {
  $cleanupErrors = @()
  if ($apiId) { try { Invoke-Aws @('apigatewayv2', 'delete-api', '--api-id', $apiId, '--region', $region) | Out-Null } catch { $cleanupErrors += "API: $_" } }
  if ($functionCreated) { try { Invoke-Aws @('lambda', 'delete-function', '--function-name', $name, '--region', $region) | Out-Null } catch { $cleanupErrors += "Lambda: $_" } }
  if ($roleCreated) { try { Invoke-Aws @('iam', 'delete-role-policy', '--role-name', $name, '--policy-name', 'pilot-log-access') | Out-Null } catch { $cleanupErrors += "policy: $_" }; try { Invoke-Aws @('iam', 'delete-role', '--role-name', $name) | Out-Null } catch { $cleanupErrors += "role: $_" } }
  if ($logCreated) { try { Invoke-Aws @('logs', 'delete-log-group', '--log-group-name', "/aws/lambda/$name", '--region', $region) | Out-Null } catch { $cleanupErrors += "logs: $_" } }
  if ($bucketCreated) { try { Invoke-Aws @('s3api', 'delete-object', '--bucket', $name, '--key', 'pilot.zip') | Out-Null; Invoke-Aws @('s3api', 'delete-bucket', '--bucket', $name, '--region', $region) | Out-Null } catch { $cleanupErrors += "bucket: $_" } }
  if ($cleanupErrors.Count) { throw "Cleanup failed ($name): $($cleanupErrors -join '; ')" }
  Write-Output "Cleanup executed: $name; api=$apiId; state=$stateFile"
}
