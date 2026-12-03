# Especificação técnica do Educacode

Guia de referência para manutenção e evolução do painel. Este documento descreve o comportamento encontrado no código-fonte; para alterações de banco, confirme sempre o esquema aplicado no projeto Supabase.

## 1. Visão da arquitetura

- Aplicação SPA com React 19, React Router 7 em `HashRouter`, Vite 8 e código misto TypeScript/JavaScript.
- Supabase JS para autenticação/dados; Chart.js para gráficos; `xlsx` e jsPDF para exportações.
- Backend opcional do Edu em Python/FastAPI, Ollama para inferência local e SQLite para o índice vetorial local.
- A inicialização acontece em [`src/main.jsx`](../src/main.jsx): monta `App` em `StrictMode` e importa os estilos globais.
- [`src/App.tsx`](../src/App.tsx) mantém autenticação, perfil, escopo UTEC, navegação e rotas.
- O frontend consulta o Supabase diretamente pelo cliente de [`src/services/supabase.ts`](../src/services/supabase.ts). [`src/services/api.ts`](../src/services/api.ts) é uma camada de ações (`acao`) que normaliza parâmetros, executa consultas/mutações e adapta os resultados para as páginas.
- Não há um servidor backend próprio neste repositório. O banco, autenticação e políticas ficam no Supabase.
- O código usa `src/pages` para telas, `src/components` para componentes e modais, `src/hooks` para estado compartilhado, `src/data` para modelos/conteúdo, `src/utils` para normalização/permissões e `src/styles` para CSS.

## 2. Ambiente e comandos

Requer Node.js 20+ e npm.

```bash
npm install
npm run dev
npm run build
npm run preview
npm run lint
npm run typecheck
```

O servidor Vite usa a porta `3000`. Não há script `test` configurado no `package.json`.

### Configuração

| Variável | Uso |
| --- | --- |
| `VITE_SUPABASE_URL` | URL do projeto Supabase. |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Chave pública do Supabase. |
| `VITE_SUPABASE_ANON_KEY` | Alternativa à chave publicável. |
| `VITE_API_URL` | Usada pelos scripts de importação do Apps Script. O despachante principal de `api.ts` consulta Supabase diretamente. |
| `VITE_EDU_API_URL` | URL opcional da API Python local do Edu, por exemplo `http://127.0.0.1:8000`. |

[`src/config.ts`](../src/config.ts) define valores padrão para a configuração do frontend. A tela de banco também permite configurar URL e chave publicável no navegador; esses valores personalizados ficam no `localStorage` do navegador atual.

**Nunca coloque uma chave `service_role` ou outra credencial privilegiada no frontend.** Variáveis `VITE_*` são incluídas no bundle do cliente. Não versione arquivos `.env` com segredos.

## 3. Inicialização, autenticação e sessão

1. [`main.jsx`](../src/main.jsx) inicia o React e monta `App`.
2. [`App.tsx`](../src/App.tsx) cria o `HashRouter` e verifica o usuário salvo no navegador.
3. O login chama `apiPost({ acao: 'login', email, senha })`.
4. [`api.ts`](../src/services/api.ts) autentica com Supabase Auth (`signInWithPassword`) e busca o perfil correspondente por e-mail em `public.usuarios`.
5. O perfil fornece `acesso`, `tipo_usuario`, UTEC e `ver_todas_utecs`. O app normaliza esses valores e conserva nome, perfil e escopo em `localStorage`.
6. Ao iniciar uma sessão existente, `validateSession()` confirma o usuário no Supabase e relê o perfil. Logout encerra a sessão Supabase e remove os dados locais de sessão.

As senhas ficam no Supabase Auth; a tabela `public.usuarios` guarda o perfil da aplicação, não a senha. O script SQL remove a antiga coluna `senha`.

### Rotas principais

As rotas estão declaradas em [`App.tsx`](../src/App.tsx). Rotas de administração fazem verificações de perfil e redirecionam usuários sem acesso ao dashboard.

| Rota | Tela |
| --- | --- |
| `/login` | Autenticação |
| `/dashboard` | Visão geral |
| `/clubes` | Lista e filtros de clubes |
| `/clubes/:clubId` | Detalhes do clube |
| `/clubes/:clubId/editar` | Edição do clube |
| `/clubes-competicao` | Clubes, competidores e encontros de competição |
| `/projetos-fic-fecom` | Projetos FIC/FECOM e seus detalhes |
| `/roteiros` | Catálogo de roteiros didáticos |
| `/galeria` | Galeria de fotos |
| `/admin/excluir-clubes` | Exclusão administrativa de clubes |
| `/admin/usuarios` | Administração de usuários e UTECs |
| `/admin/banco-de-dados` | Configuração, exportação e controles do banco |

## 4. Perfis e permissões

As regras de interface estão centralizadas em [`src/utils/permissions.ts`](../src/utils/permissions.ts). Use os helpers existentes em vez de duplicar verificações nas páginas.

| Perfil | Comportamento geral |
| --- | --- |
| `leitor` | Consulta informações; não cria ou altera registros. |
| `editor` | Cria/edita clubes dentro do escopo UTEC, registra alunos e encontros e pode enviar mídias. Não exclui registros. |
| `administrador` | Gerencia conteúdo e usuários dentro das permissões administrativas; pode excluir registros permitidos. |
| `superadmin` | Acesso administrativo global, incluindo controle do banco. |

Roteiros são visíveis a todos os perfis; a gestão de roteiros é administrativa. A gestão de usuários é restrita a administradores; o administrador padrão tem limites ao gerenciar outros perfis. O acesso ao controle do banco é exclusivo do superadmin e usa validação adicional de senha ao desbloquear a tela.

O escopo UTEC também considera `id_utec` e `ver_todas_utecs`. `useClubes` e as páginas de projetos/competição aplicam filtros de escopo no frontend.

### Limite importante de segurança

As permissões da interface melhoram a experiência, mas não substituem autorização no banco. O SQL atual habilita RLS e exige autenticação; as políticas geradas permitem leitura a usuários autenticados e aplicam regras gerais de perfil para escrita/exclusão. O escopo por UTEC e várias regras específicas são aplicados no frontend. Ao adicionar dados sensíveis ou exigir isolamento de UTEC como fronteira de segurança, implemente e valide políticas RLS por linha no Supabase.

## 5. Dados e persistência

O esquema base está em [`supabase-setup.sql`](../supabase-setup.sql). Ele cria tabelas, índices, gatilhos de `updated_at` e políticas RLS.

| Tabela | Finalidade / relações principais |
| --- | --- |
| `utecs` | Unidades e escopos de usuário. |
| `usuarios` | Perfil, acesso e vínculo UTEC; associado ao usuário do Supabase Auth pelo e-mail. |
| `clubes` | Clubes regulares; relaciona-se a UTEC, alunos e encontros. |
| `alunos` | Alunos vinculados a `clubes`. |
| `encontros` | Aulas/encontros vinculados a `clubes`. |
| `roteiros_didaticos` | Catálogo de roteiros e conteúdo pedagógico. |
| `clubes_competicao` | Equipes e competições. |
| `competidores` | Alunos vinculados a clubes de competição. |
| `encontros_competicao` | Treinos/encontros das equipes. |
| `projetos_fic_fecom` | Projetos FIC/FECOM vinculados a UTEC. |
| `integrantes_projeto` | Integrantes vinculados a projetos. |
| `galeria_fotos` | URL e metadados das fotos; o frontend não usa Supabase Storage diretamente. |
| `auditoria` | Registro de ações administrativas e eventos auditáveis. |

As tabelas de competição usam UUID para alguns identificadores; clubes regulares e a maioria das entidades usam IDs numéricos. Não presuma o mesmo tipo de ID entre módulos.

### Camada de ações

[`api.ts`](../src/services/api.ts) exporta `apiGet` e `apiPost`, que recebem um objeto com `acao`. Os `case` desses métodos mapeiam ações para tabelas Supabase e convertem nomes/campos entre o esquema e os modelos usados nas páginas. Exemplos de leitura: `listar_clubes`, `listar_alunos`, `listar_encontros`, `listar_roteiros`, `listar_galeria`, `listar_clubes_competicao` e `listar_projetos_fic_fecom`. Exemplos de escrita: `salvar_clube`, `salvar_aluno`, `salvar_encontro`, `salvar_roteiro` e `salvar_projeto_fic_fecom`.

Ao alterar uma ação:

1. Atualize o contrato de entrada/saída usado pela página.
2. Atualize o `case` correspondente em [`api.ts`](../src/services/api.ts) e a normalização, se necessária.
3. Atualize o SQL/schema e as políticas RLS quando novos campos ou tabelas forem usados.
4. Verifique relações, IDs, estados e perfis nas telas afetadas.

[`useClubes`](../src/hooks/useClubes.ts) centraliza carregamento, normalização e operações de clubes regulares. [`src/utils/clubes.ts`](../src/utils/clubes.ts) normaliza registros recebidos em formatos legados.

### Controle do banco

[`DatabaseControlPage.tsx`](../src/pages/DatabaseControlPage.tsx) oferece teste de conexão, configuração de Supabase, exportação e controles administrativos. [`databaseControl.ts`](../src/services/databaseControl.ts) gera estatísticas e exportações XLSX/CSV. O reset anual atual salva um backup no `localStorage` e limpa coleções locais de compatibilidade de clubes de competição e projetos; **não é um apagamento geral das tabelas Supabase**.

## 6. Assistente Edu

O Edu tem dois modos. Sem `VITE_EDU_API_URL`, mantém a FAQ local em [`src/data/eduKnowledge.ts`](../src/data/eduKnowledge.ts). Com essa variável configurada, a interface chama o backend Python/FastAPI em [`backend/app`](../backend/app), e as perguntas são respondidas via Ollama local.

### Fluxo do modo RAG local

1. A interface obtém o access token da sessão Supabase e envia a pergunta à API `POST /chat`.
2. O backend valida o token com Supabase Auth e carrega o perfil atual em `public.usuarios`; não confia em perfil enviado pelo navegador.
3. Perguntas de diagnóstico consultam um conjunto fixo de indicadores agregados. Contagens individuais reconhecidas também usam consultas fixas (clubes, escolas distintas com clube, alunos de clubes regulares, competição e projetos). Outras perguntas passam pela classificação do Ollama.
4. Perguntas do guia usam embeddings Ollama para recuperar trechos do Markdown em [`backend/knowledge`](../backend/knowledge), depois pedem ao modelo uma resposta baseada nos trechos recuperados. A resposta lista as fontes.
5. Consultas analíticas leem apenas IDs técnicos, status e UTEC necessários para agregar: total/status de clubes e projetos, clubes sem encontro/treino registrado e, para perfis globais, distribuição por UTEC. O Ollama recebe apenas o snapshot agregado, não nomes ou registros individuais. As contagens também usam tabelas/colunas fixas e o filtro de `id_utec` derivado do perfil. Nunca são executados SQL ou filtros escritos pelo modelo.

O diagnóstico é um retrato do estado atual, não uma análise de tendência ou de causalidade. Ausência de encontro registrado não prova que a atividade não ocorreu; status pendente não prova atraso sem datas/prazos. Para comparar evolução ao longo do tempo, seria necessário planejar e persistir snapshots históricos com controles de acesso e retenção.

O backend usa a chave **publicável/anon** junto do JWT da sessão e não precisa de `service_role`. Ele não oferece endpoints genéricos de consulta. O banco atual tem políticas RLS amplas para leitura autenticada; portanto, o filtro UTEC implementado limita as consultas do Edu, mas não substitui políticas RLS por linha para proteger o banco inteiro.

### Executar localmente

Pré-requisitos: Python 3.10+, Ollama instalado e os modelos escolhidos baixados.

```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `backend/.env` com o URL Supabase e a chave publicável do projeto. Nunca use `service_role`. Se o Educacode estiver configurado para outro projeto Supabase no navegador, use o mesmo projeto para o backend.

Com Ollama rodando:

```powershell
python -m app.index
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Na raiz do projeto, configure `VITE_EDU_API_URL=http://127.0.0.1:8000` em `.env.local` e reinicie o Vite. O arquivo `.env.local` não deve ser commitado. Se a variável não estiver configurada, o Edu continua usando a FAQ local.

O índice é criado em `backend/data/edu-index.sqlite3`, ignorado pelo Git, e deve ser reconstruído com `python -m app.index` após alterar os documentos. Os modelos Ollama são baixados separadamente e ocupam espaço em disco. O backend é para desenvolvimento local; não o exponha publicamente sem implementar controles de origem, abuso, disponibilidade e segurança adequados.

Testes do backend:

```powershell
cd backend
python -m unittest discover -s tests
```

### Alterar conteúdo e consultas

- Edite o guia em `backend/knowledge/*.md` e reindexe.
- Edite as respostas FAQ/sugestões em [`src/data/eduKnowledge.ts`](../src/data/eduKnowledge.ts), usadas no modo sem backend.
- Novos acessos ao banco exigem uma intenção explicitamente permitida em `ollama.py`, validação no backend e função com tabela/colunas limitadas em `supabase_access.py`. Preserve o escopo UTEC e retorne dados agregados; nunca crie um executor de SQL livre.
- O guia RAG deve conter apenas processos gerais. Para indexar documentação restrita, adicione metadados de acesso e aplique a autorização no backend antes da recuperação; não use somente a filtragem visual do frontend.
- A configuração CORS do backend só permite origens localhost por padrão.

## 7. Integrações e recursos complementares

- O runtime principal acessa Supabase diretamente. `API_URL`/`VITE_API_URL` ainda aparece em [`config.ts`](../src/config.ts), mas [`api.ts`](../src/services/api.ts) não o usa para as chamadas do app.
- [`import-clubes.mjs`](../scripts/import-clubes.mjs) e [`import-alunos.mjs`](../scripts/import-alunos.mjs) são utilitários separados: recebem um arquivo JSON e enviam registros ao endpoint Apps Script. Os comandos npm correspondentes aceitam o caminho após `--`, por exemplo `npm run import:clubes -- caminho/clubes.json`. Configure `VITE_API_URL` para esses scripts quando necessário.
- [`manifest.webmanifest`](../public/manifest.webmanifest) e os ícones definem metadados de instalação do app.
- [`main.jsx`](../src/main.jsx) importa os estilos atuais e os estilos legados; verifique ambos antes de alterar layout global.

## 8. Qualidade e manutenção

- ESLint: `npm run lint`.
- TypeScript: `npm run typecheck`; a configuração usa `strict`, `allowJs` e `noEmit`.
- Build de produção: `npm run build`.
- Backend Python: `python -m unittest discover -s tests` dentro de `backend`.
- Não há runner de testes frontend configurado atualmente.
- O projeto usa `.tsx` e `.jsx`; preserve o padrão e os contratos existentes ao adicionar módulos.
