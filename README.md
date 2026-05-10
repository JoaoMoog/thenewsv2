# TheNews

Bot diário de notícias por tema. Roda localmente, busca no Google News, resume com AWS Bedrock (Claude Haiku 4.5) e gera um digest navegável via React + API local (também HTML estático para uso sem UI).

## Como funciona

1. Você cadastra os temas que te interessam em `config/topics.yaml`.
2. Um cron dispara o bot às 07:00 todo dia (ou você dispara manualmente pela UI).
3. O bot busca notícias do dia em PT/EN, deduplica, agrupa similares, resume e dá um score de relevância para cada uma.
4. Resultado vira `data/digests/YYYY-MM-DD.json` (consumido pela UI) e `YYYY-MM-DD.html` (fallback estático).

Sem banco de dados — tudo em arquivos JSON (`data/seen.json` para dedup, `data/cache/*.json` para cache de respostas Bedrock).

## Setup

```bash
# 1. Instalar deps Python (uv recomendado, pip também serve)
uv sync
# ou:
pip install -e .

# 2. Instalar deps frontend
cd web
npm install
cd ..

# 3. Cadastrar seus temas
$EDITOR config/topics.yaml

# 4. Subir backend (FastAPI em 127.0.0.1:8765)
thenews-serve
# Em outro terminal — frontend dev (Vite em :5173 com proxy /api)
cd web && npm run dev
# Abrir http://127.0.0.1:5173

# 5. Configurar credenciais AWS pela UI
#    Clique em "Configurar AWS" no topo direito.
#    Preencha região + access keys (ou profile).
#    Botão "Salvar e validar" valida via STS antes de gravar em .env.
```

### Build do frontend (single-port)

Se quiser servir tudo pela API (sem precisar do dev server do Vite):

```bash
cd web && npm run build  # gera web/dist
cd ..
thenews-serve            # serve API + SPA em http://127.0.0.1:8765
```

### CLI tradicional (sem UI)

```bash
python -m thenews --dry-run     # busca e lista, NÃO chama Bedrock
python -m thenews                # pipeline completo
open data/digests/index.html    # ver o histórico HTML
```

### Cron

```bash
bash scripts/install_cron.sh  # 07:00 todo dia
```

## Pré-requisitos

- Python 3.11+
- Node 18+ (para o frontend)
- Conta AWS com Bedrock + Claude Haiku 4.5 habilitado na região configurada
- Permissões IAM mínimas: `bedrock:InvokeModel`, `sts:GetCallerIdentity`

## Segurança das credenciais

- A UI grava credenciais em `.env` local (gitignored).
- API só faz bind em `127.0.0.1` — não exposta na rede.
- Preflight STS valida antes de salvar (rejeita chave inválida com erro claro).
- Secret nunca volta no GET — só preview mascarado (`AKIA...XXXX`).
- **Se você expôs uma chave AWS em commit público:** rotacione no console IAM (Deactivate + Delete). AWS auto-quarentena chaves expostas; tentativas de uso retornam `UnrecognizedClientException`.

## Endpoints API

| Método | Caminho | Descrição |
|--------|---------|-----------|
| `GET` | `/api/digests` | Lista de datas de digests |
| `GET` | `/api/digests/{date}` | Conteúdo do digest do dia |
| `GET` | `/api/credentials` | Status mascarado das credenciais |
| `POST` | `/api/credentials` | Valida (STS) + grava em `.env` |
| `DELETE` | `/api/credentials` | Remove credenciais do `.env` |
| `POST` | `/api/run` | Dispara pipeline em background |
| `GET` | `/api/run/{run_id}` | Status de uma run |
| `GET` | `/api/run` | Lista últimas 50 runs |

## Estrutura

```
config/topics.yaml          # você edita aqui
src/thenews/                # backend
  ├── ai/bedrock.py         # Bedrock client + STS preflight
  ├── api/                  # FastAPI app
  ├── render/render.py      # HTML + JSON output
  ├── sources/              # fetcher Google News
  └── storage/files.py      # persistência JSON
web/                        # frontend Vite + React
data/                       # gerado em runtime (gitignored)
  ├── seen.json             # hashes de notícias já vistas
  ├── cache/                # respostas Bedrock cacheadas
  └── digests/              # YYYY-MM-DD.{html,json} + index
scripts/install_cron.sh
```
