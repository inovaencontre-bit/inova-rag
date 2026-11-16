# Encontra · contrato da API (front ↔ back-end RAG)

Este documento descreve o que o front-end do Encontra espera do back-end. Ele vale para quem vai implementar o pipeline RAG em Python. Com este contrato atendido, o front funciona sem nenhuma mudança de código.

## Como ligar o front ao back-end

O front decide sozinho entre o mock e o servidor pela variável `VITE_API_URL`:

```bash
# Sem a variável: usa as patentes fictícias de src/mock/
npm run dev

# Com a variável: fala com o back-end
VITE_API_URL=http://localhost:8000 npm run dev
```

No Windows (PowerShell): `$env:VITE_API_URL="http://localhost:8000"; npm run dev`.

Toda a comunicação fica em `src/api/assistant.ts`. Nenhum componente importa `src/mock/` nem chama `fetch`.

## Convenções

- **Formato:** JSON em UTF-8. Nomes de campo em camelCase, como nos exemplos.
- **Datas:** ISO 8601. Use `aaaa-mm-dd` para datas de patente e despachos (`"2024-03-12"`), e data e hora completas para `updatedAt` (`"2026-11-15T14:03:00Z"`).
- **Número do pedido:** sempre no formato de exibição, com espaços (`"BR 10 2019 990341-7"`). Na URL ele vai codificado (`BR%2010%202019%20990341-7`).
- **CORS:** em desenvolvimento, o front roda em `http://localhost:5173`. Libere essa origem e os métodos `GET, POST, PATCH, DELETE`.
- **Erros:** qualquer status diferente de 2xx, ou falha de rede, vira na tela o estado "Não consegui me conectar… Tentar de novo". O corpo do erro não é lido.

## Tipos

```ts
type PatentStatus = 'depositado' | 'publicado' | 'em-exame' | 'exigencia'
  | 'concedida' | 'indeferida' | 'arquivada' | 'extinta';

type Filter = { kind: 'status' | 'ipc' | 'periodo' | 'patente'; value: string };
// status  → um PatentStatus                    ex.: "exigencia"
// ipc     → subclasse IPC                      ex.: "C10L"
// periodo → "4-semanas" | "6-meses" | "1-ano"  (relativo à data de hoje)
// patente → número do pedido                   ex.: "BR 10 2019 990341-7"

type Patent = {
  number: string;        // "BR 10 2019 990341-7"
  title: string;
  laySummary: string;    // resumo leigo de 1–2 linhas, usado no cartão
  status: PatentStatus;
  ipc: string;           // "C10L 1/02"
  holder: string;
  inventors: string[];
  filedAt: string;       // depósito
  publishedAt?: string;
  grantedAt?: string;
  inpiUrl: string;       // link para o documento no INPI
};

type Citation = { n: number; patentNumber: string; section: string };

type Source = {
  n: number;                   // mesmo n do marcador [n] no texto
  patentNumber: string;
  title: string;
  section: string;             // "Reivindicação 1" | "Resumo" | "Relatório descritivo" | "Despacho 6.1" …
  excerpt: string;             // trecho recuperado pelo RAG
  highlight: [number, number]; // [início, fim) da parte usada na resposta, dentro de excerpt
  inpiUrl: string;
};

type DeadlineRow = {
  patentNumber: string; title: string; citation: number;
  rpi: number; publishedAt: string; deadline: string; status: PatentStatus;
};

type AssistantResponse = {
  answer: string;              // markdown simples com marcadores [n]
  citations: Citation[];
  sources: Source[];
  patents: Patent[];           // viram os cartões abaixo da resposta
  table?: { kind: 'deadlines'; rows: DeadlineRow[] };  // resposta em tabela (exigências e prazos)
  empty?: boolean;             // true = nada encontrado (mostra o estado vazio)
  followUps: string[];         // sugestões de continuação (2–3)
};
```

### Regras que o front assume

1. **Toda frase com fato tem um `[n]`, e todo `[n]` existe em `citations` e em `sources`.** Um `[n]` sem fonte aparece como texto cru; a regra do design system é "fonte oficial sempre à vista".
2. **Os `n` começam em 1 e são sequenciais**, na ordem em que as fontes aparecem.
3. **`highlight` usa índices do texto `excerpt`.** Em Python, `excerpt.find(trecho)` dá o início. Para o português, que não tem emoji, os índices do Python coincidem com os do JavaScript.
4. **O markdown suportado** é: parágrafos separados por linha em branco, listas com `- ` e `**negrito**`. Não use títulos, links nem tabelas em markdown; para tabelas, use o campo `table`.
5. **Resposta em tabela** (ex.: exigências): preencha `table` e deixe o texto curto. Com `table` presente, os cartões não aparecem. O prazo de resposta é a data de publicação na RPI + 90 dias.
6. **Nada encontrado:** devolva `empty: true`, `citations: []` e `patents: []`. Coloque em `followUps` 2 buscas próximas no formato `"Buscar <tema>"`; clicar nelas envia a pergunta direto.

## Endpoints

### `POST /ask`: pergunta ao assistente (streaming)

Requisição:

```http
POST /ask
Content-Type: application/json
Accept: text/event-stream

{
  "conversationId": "365e88c9-fe6d-48d6-b1ec-de16614b6f40",
  "question": "Quais patentes da UFRJ temos em biocombustíveis?",
  "filters": [{ "kind": "status", "value": "concedida" }]
}
```

- `conversationId` é gerado pelo front (UUID) na primeira pergunta e repetido nas seguintes. Use-o para guardar o histórico e dar contexto às perguntas de continuação. Se o id não existir, crie a conversa, usando a primeira pergunta como título.
- `filters` pode vir vazio. Aplique os filtros na recuperação, não depois da geração.

A resposta é `text/event-stream` (Server-Sent Events), com eventos **nesta ordem**:

| evento | `data` | quando |
|---|---|---|
| `step` | `{"step": 1, "patentCount": 612}` | começou a entender a pergunta |
| `step` | `{"step": 2, "patentCount": 612}` | começou a buscar trechos (`patentCount` = tamanho da base) |
| `sources` | `{"citations": [...], "sources": [...]}` | recuperação terminou; **antes** do texto |
| `step` | `{"step": 3, "patentCount": 612}` | começou a escrever |
| `delta` | `{"text": "Encontrei "}` | pedaços do texto, quantos quiser |
| `done` | um `AssistantResponse` completo | fim; o front usa este objeto como versão final |
| `error` | `{"message": "..."}` | falha; o front mostra "Tentar de novo" |

Exemplo do que vai pelo fio:

```text
event: step
data: {"step": 1, "patentCount": 612}

event: sources
data: {"citations": [{"n": 1, "patentNumber": "BR 10 2019 990341-7", "section": "Reivindicação 1"}], "sources": [ ... ]}

event: step
data: {"step": 3, "patentCount": 612}

event: delta
data: {"text": "Encontrei **3 patentes** "}

event: done
data: {"answer": "Encontrei **3 patentes** ... [1]", "citations": [...], "sources": [...], "patents": [...], "followUps": [...]}
```

Detalhes:

- **Por que as fontes vêm antes do texto:** para os marcadores `[n]` já nascerem clicáveis enquanto o texto chega.
- **Como enviar o texto:** junte os `delta` na ordem. Envie `**negrito**` e `[n]` inteiros dentro de um mesmo `delta`, sem quebrar no meio, para o markdown não piscar cru.
- **Botão "Parar":** o front cancela a requisição (o cliente fecha a conexão). O servidor deve parar de gerar quando perceber a desconexão.
- **Fim do stream:** se o stream terminar sem `done`, o front trata como erro.
- **Eventos novos:** eventos desconhecidos são ignorados, então dá para acrescentar eventos sem quebrar o front.

### `GET /conversations`: histórico da sidebar

```json
[
  { "id": "1", "title": "Patentes em biocombustíveis", "updatedAt": "2026-11-15T14:03:00Z" },
  { "id": "3", "title": "Explicação BR 10 2021 990112-3", "updatedAt": "2026-11-14T09:12:00Z" }
]
```

O front agrupa em Hoje, Ontem, Últimos 7 dias e Mais antigas pelo `updatedAt`.

### `GET /conversations/{id}`: abrir uma conversa antiga

```json
{
  "turns": [
    { "question": "Quais patentes da UFRJ temos em biocombustíveis?", "response": { "answer": "...", "citations": [], "sources": [], "patents": [], "followUps": [] } }
  ],
  "filters": [{ "kind": "status", "value": "exigencia", "tagLabel": "Status: Exigência" }]
}
```

Em `filters`, devolva o `tagLabel` que o front enviou guardado. Se não guardar, use o formato `"<Rótulo>: <Valor>"`.

### `PATCH /conversations/{id}`: renomear

Corpo `{ "title": "Novo nome" }`. Responda `204`.

### `DELETE /conversations/{id}`: excluir

Responda `204`.

### `GET /patents/{número}`: ficha da patente

Devolve um `Patent` com mais quatro campos:

```json
{
  "number": "BR 10 2019 990341-7",
  "...": "demais campos de Patent",
  "plainSummary": "Esta invenção transforma óleo de cozinha usado em biodiesel...",
  "technicalSummary": "Processo de produção de biodiesel por transesterificação...",
  "claims": ["Processo de produção de biodiesel caracterizado por..."],
  "history": [
    { "date": "2024-03-12", "rpi": 2774, "code": "16.1", "description": "Concessão da patente" },
    { "date": "2019-07-15", "description": "Depósito" }
  ]
}
```

- `history` são os despachos da RPI, em qualquer ordem (o front ordena do mais recente para o mais antigo). O despacho mais recente é tratado como o status atual.
- Com `claims: []`, a aba "Reivindicações" aparece desabilitada.

## Exemplo mínimo em FastAPI

```python
import json
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["*"], allow_headers=["*"])

class Filter(BaseModel):
    kind: str
    value: str

class Ask(BaseModel):
    conversationId: str
    question: str
    filters: list[Filter] = []

def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

@app.post("/ask")
async def ask(body: Ask):
    async def stream():
        yield sse("step", {"step": 1, "patentCount": 612})
        yield sse("step", {"step": 2, "patentCount": 612})
        sources = ...            # recuperação (retriever + filtros)
        yield sse("sources", {"citations": ..., "sources": sources})
        yield sse("step", {"step": 3, "patentCount": 612})
        answer = ""
        async for chunk in ...:  # geração do LLM
            answer += chunk
            yield sse("delta", {"text": chunk})
        yield sse("done", {"answer": answer, "citations": ..., "sources": sources,
                           "patents": ..., "followUps": ...})
    return StreamingResponse(stream(), media_type="text/event-stream")
```

## Como testar a integração

1. Suba o back-end e rode o front com `VITE_API_URL` apontando para ele.
2. Faça uma pergunta e confira, nesta ordem:
   - as 3 etapas aparecem;
   - o texto chega aos poucos;
   - clicar em `[1]` abre o painel com o trecho em destaque;
   - "Ver ficha" abre a ficha com o histórico da RPI.
3. Clique em "Parar" no meio de uma resposta: aparece "Você parou a resposta" e o servidor deve parar de gerar.
4. Desligue o servidor e pergunte de novo: aparece "Não consegui me conectar…" com "Tentar de novo".
