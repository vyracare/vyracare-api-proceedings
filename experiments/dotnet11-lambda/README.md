# Piloto .NET 11 em emulador Lambda: NAO PUBLICAR

Esta branch e um experimento isolado; nao atualiza a funcao Lambda nem o ambiente AWS. Ela muda o alvo para net11.0 e usa SDK 11.0.100, mas ainda nao possui CI/CD, infraestrutura, estrategia de atualizacao da imagem, auditoria de seguranca, rollback ou teste no Lambda real.

1. Em container com SDK 11, executar `dotnet test Vyracare.Api.Proceedings.Tests/Vyracare.Api.Proceedings.Tests.csproj -c Release`.
2. Publicar self-contained linux-x64: `dotnet publish Vyracare.Api.Proceedings.csproj -c Release -r linux-x64 --self-contained true -o <pasta-publicacao>`.
3. Construir imagem local com `docker build -f experiments/dotnet11-lambda/Dockerfile -t vyracare-proceedings-dotnet11-pilot <pasta-publicacao>`. A imagem adiciona ICU: a imagem base provided.al2023 nao possui essa biblioteca e a aplicacao aborta sem ela.
4. Executar MongoDB e a imagem em uma rede Docker isolada, configurando `Mongo__ConnectionString=mongodb://mongo:27017`, `Mongo__Database=synthetic`, `Jwt__Key=synthetic-signing-key-do-not-use-for-real`, `Jwt__Issuer=synthetic`, `Jwt__Audience=synthetic`. Expor o emulador apenas em localhost:5096.
5. Executar `node experiments/dotnet11-lambda/smoke.cjs`. O teste usa somente dados e chave sinteticos, verifica health, ausencia de token, tenant ausente, criacao e isolamento entre dois tenants.

Nunca usar este script contra AWS, dados reais ou com credenciais reais. O sucesso do emulador nao prova desempenho, seguranca ou comportamento de uma funcao implantada no Lambda.
