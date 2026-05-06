# TheNews

Bot diário de notícias por tema. Roda localmente, busca no Google News, resume com AWS Bedrock (Claude Haiku 4.5) e gera um digest HTML que você abre no browser.

## Como funciona

1. Você cadastra os temas que te interessam em `config/topics.yaml`.
2. Um cron dispara o bot às 07:00 todo dia.
3. O bot busca notícias do dia em PT/EN, deduplica, agrupa similares, resume e dá um score de relevância para cada uma.
4. O resultado vira `data/digests/YYYY-MM-DD.html` + um `index.html` com o histórico.

Sem banco de dados — toda persistência é em arquivos JSON locais (`data/seen.json` para dedup, `data/cache/*.json` para cache de respostas Bedrock).

## Setup

```bash
# 1. Instalar deps (uv recomendado, pip também serve)
uv sync
# ou:
pip install -r requirements.txt

# 2. Configurar AWS
cp .env.example .env
$EDITOR .env

# 3. Cadastrar seus temas
$EDITOR config/topics.yaml

# 4. Testar manualmente
python -m thenews --dry-run     # busca e lista, NÃO chama Bedrock
python -m thenews                # pipeline completo
open data/digests/index.html    # ver o histórico

# 5. Instalar cron (07:00 todo dia)
bash scripts/install_cron.sh
```

## Pré-requisitos

- Python 3.11+
- Conta AWS com acesso ao Bedrock e ao modelo Claude Haiku 4.5 habilitado na região configurada
- Credenciais AWS configuradas (`~/.aws/credentials` ou env vars)

## Estrutura

```
config/topics.yaml          # você edita aqui
src/thenews/                # código
data/                       # gerado em runtime (gitignored)
  ├── seen.json             # hashes de notícias já vistas
  ├── cache/                # respostas Bedrock cacheadas
  └── digests/              # HTMLs gerados
scripts/install_cron.sh     # instala o cron
```
