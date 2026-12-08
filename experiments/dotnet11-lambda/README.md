# Piloto .NET 11 em emulador Lambda: NAO PUBLICAR

Esta branch e um experimento isolado; nao atualiza as funcoes nem os ambientes existentes. Ela muda o alvo para net11.0 e usa SDK 11.0.100, mas ainda nao possui CI/CD, infraestrutura permanente, estrategia de atualizacao, auditoria de seguranca ou rollback. O teste em Lambda temporaria e descrito abaixo.

1. Em container com SDK 11, executar `dotnet test Vyracare.Api.Proceedings.Tests/Vyracare.Api.Proceedings.Tests.csproj -c Release`.
2. Publicar self-contained linux-x64: `dotnet publish Vyracare.Api.Proceedings.csproj -c Release -r linux-x64 --self-contained true -o <pasta-publicacao>`.
3. Construir imagem local com `docker build -f experiments/dotnet11-lambda/Dockerfile -t vyracare-proceedings-dotnet11-pilot <pasta-publicacao>`. A imagem adiciona ICU: a imagem base provided.al2023 nao possui essa biblioteca e a aplicacao aborta sem ela.
4. Executar MongoDB e a imagem em uma rede Docker isolada, configurando `Mongo__ConnectionString=mongodb://mongo:27017`, `Mongo__Database=synthetic`, `Jwt__Key=synthetic-signing-key-do-not-use-for-real`, `Jwt__Issuer=synthetic`, `Jwt__Audience=synthetic`. Expor o emulador apenas em localhost:5096.
5. Executar `node experiments/dotnet11-lambda/smoke.cjs`. O teste usa somente dados e chave sinteticos; verifica health, ausencia de token, tenant ausente, validacao de entrada, criacao, isolamento entre dois tenants por lista e por ID, texto acentuado, valor decimal e datas UTC.

Nunca usar o script smoke.cjs contra AWS, dados reais ou com credenciais reais. O sucesso do emulador nao prova desempenho, seguranca ou comportamento de uma funcao implantada no Lambda.

## Experimento ZIP em Lambda isolada

O pacote self-contained linux-x64 foi preparado com as bibliotecas ICU 67 (`libicudata`, `libicui18n` e `libicuuc`) extraidas da imagem local baseada em `provided.al2023`, colocadas em `lib/` com sufixo `.so.67`. O ambiente usa `DOTNET_SYSTEM_GLOBALIZATION_APPLOCALICU=67`. Essas bibliotecas exigem estrategia de versao e atualizacao de seguranca antes de qualquer uso permanente.

O script `make-zip.py <stage> <novo-arquivo.zip>` cria o ZIP com `bootstrap` executavel e confere alguns requisitos de configuracao sintetica. Essa verificacao nao substitui a revisao de todos os arquivos para evitar dados ou credenciais reais. Execute os testes com `python3 -m unittest discover -s experiments/dotnet11-lambda -p test_make_zip.py`.

`validate_runtime_zip.py <arquivo.zip> <nome-do-assembly>` verifica estrutura, limite descompactado, caminhos, bootstrap executável, cabeçalhos ELF x86-64, bibliotecas do runtime e ICU, configuração self-contained .NET 11 e CRC. É uma verificação estrutural: não executa o pacote, não comprova conteúdo completo dos binários, autenticidade, ausência de segredos ou vulnerabilidades, nem autoriza deploy. O empacotador permanece limitado a configuração sintética.

Em funcao temporaria `provided.al2023` na AWS, sem VPC, sem acesso a Parameter Store ou banco e com configuracao sintetica, o health retornou 200; acesso protegido sem token retornou 401 e token sintetico sem empresa retornou 403. A funcao, bucket privado, role e logs temporarios foram removidos e sua ausencia verificada. O ZIP do experimento teve 67.890.421 bytes comprimidos e foi enviado via S3, pois supera o limite de upload direto. Esse teste nao cobre API Gateway, banco real ou CRUD entre tenants na AWS; o CRUD entre tenants foi exercitado apenas no emulador local.

Esta branch permanece experimental. Antes de migrar ambientes, faltam definir runtime e atualizacoes de ICU/.NET, supply chain e seguranca, observabilidade, pipeline, rollback e testes de integracao e isolamento completos. Nao altera dev, homologacao ou producao.

O teste ampliado tambem foi executado usando o conteudo do ZIP e ICU app-local, com MongoDB sintetico em rede Docker isolada. Isso nao substitui testes com MongoDB ou API Gateway no Lambda real nem uma suite completa de valores e culturas.

## CI experimental

A branch experimental possui workflow exclusivo de push que executa testes .NET e do empacotador, publica um binario self-contained e verifica um ZIP sintetico. O workflow nao recebe credenciais AWS, nao envia artefatos e nao implanta ambientes. A imagem `provided.al2023` e a versao do pacote ICU estao fixadas no Dockerfile; isso nao fixa todas as dependencias nem comprova reprodutibilidade ou seguranca. A atualizacao deliberada dos pins e a auditoria de vulnerabilidades permanecem obrigatorias. Os resultados so podem ser considerados apos verificar o run real no GitHub.
A CI faz auditoria NuGet dos projetos de aplicacao e testes, incluindo dependencias transitivas. A restauracao falha para avisos NU1900 a NU1905: vulnerabilidades conhecidas de qualquer severidade ou falha/ausencia dos dados de auditoria. Isso depende das fontes NuGet configuradas e nao verifica ICU, imagem base, outros componentes nativos nem vulnerabilidades desconhecidas.
A imagem de construcao aplica atualizacoes de pacotes da release Amazon Linux `2023.12.20261127`, fixada no Dockerfile. Uma varredura local Trivy 0.68.2 em 03/12/2026 identificou oito achados altos em pacotes do sistema na imagem anterior e nenhum alto ou critico na imagem atualizada, conforme a base consultada. O container e usado no experimento para extrair ICU; a maioria dos pacotes do sistema nao e incluida no ZIP, e este resultado nao comprova o estado da plataforma Lambda ou a ausencia de outros riscos. A consulta e pontual, nao substitui varredura automatica, SBOM e processo de atualizacao.
O workflow experimental tambem varre a imagem com Trivy fixado por digest e falha em achados de severidade alta ou critica, ou em erros da ferramenta. A base de vulnerabilidades e externa e mutavel; o scanner pode exigir atualizacao e apresenta apenas riscos conhecidos reconhecidos pelas suas fontes. O teste inclui a imagem de construcao inteira, e nao representa automaticamente o conteudo ou o runtime do ZIP implantado.
A CI gera um SBOM CycloneDX da imagem de construcao sintetica, valida seu formato e lista de componentes e o retém por sete dias como artefato do run. Esse inventario nao e automaticamente o SBOM do ZIP, da plataforma Lambda ou de producao; nao substitui verificacao de licencas, proveniencia e atualizacao continua.
O smoke sequencial inclui valores sinteticos 0,01; 99,99; 1.234,56; e 999.999,99 e confere persistencia e isolamento da outra empresa. Tentativa local de chamadas simultaneas fez o Lambda Runtime Interface Emulator encerrar com panic interno (nil pointer), portanto ela nao mede concorrencia da aplicacao; validar concorrencia em infraestrutura adequada continua pendente. O smoke requer Mongo isolado e nao faz parte do workflow atual.
`concurrency-smoke.cjs` aceita apenas API HTTP local na porta 5098 e usa JWTs e empresas sinteticas. Com a aplicacao servida por Kestrel e MongoDB em rede Docker isolada, ele executa 20 criacoes simultaneas, confere IDs, precos e isolamento entre as empresas. Nao executa em AWS, nao mede concorrencia do Lambda ou capacidade de producao. A CI experimental executa esse teste em containers isolados.

## Concorrencia de autenticacao em Lambda isolada

`aws-auth-concurrency-pilot.ps1 -ZipPath <zip>` cria um bucket privado, role restrita a logs, funcao Lambda sem VPC e API Gateway temporarios, com configuracao sintetica. Antes de enviar trafego, `aws-auth-concurrency.cjs` confere nome, integracao, runtime, ausencia de VPC e configuracao sintetica. O teste envia 20 chamadas simultaneas sem banco: token ausente, token invalido, usuario sem empresa e payload invalido. Use somente um ZIP sintetico previamente revisado; `-ValidateOnly` executa a verificacao basica sem acessar a AWS, mas nao comprova ausencia de outros dados sensiveis no ZIP.

O script tenta remover os recursos especificos em `finally` e informa o caminho do registro temporario. Confirme a ausencia de API, funcao, role, bucket e logs apos a execucao; falhas de limpeza exigem tratamento. O ensaio pode gerar custos. Ele nao testa gravacoes, isolamento com banco no Lambda, carga prolongada ou capacidade de producao.
