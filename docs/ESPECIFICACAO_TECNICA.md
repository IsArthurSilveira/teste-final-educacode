# Especificação técnica do Educacode

Guia de referência para manutenção e evolução do painel. Este documento descreve o comportamento encontrado no código-fonte; para alterações de banco, confirme sempre o esquema aplicado no projeto Supabase.

## 1. Visão da arquitetura

- Aplicação SPA com React 19, React Router 7 em `HashRouter`, Vite 8 e código misto TypeScript/JavaScript.
- Supabase JS para autenticação/dados; Chart.js para gráficos; `xlsx` e jsPDF para exportações.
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

O Edu é um componente local, sem modelo generativo e sem chamada a serviço externo.

- Interface: [`src/components/EduChatbot.tsx`](../src/components/EduChatbot.tsx).
- Perguntas, palavras-chave e respostas: [`src/data/eduKnowledge.ts`](../src/data/eduKnowledge.ts).
- O texto é normalizado e comparado com palavras-chave; a melhor correspondência disponível é respondida. Sem correspondência, o Edu oferece uma resposta de fallback.
- `canView` de cada tópico usa os helpers de permissões. As sugestões são filtradas pelo perfil; uma pergunta restrita recebe uma resposta genérica. Não inclua segredos nem dados privados nessa base: ela é compilada no frontend.
- As mensagens ficam apenas no estado React e não são enviadas a API nem persistidas.
- O widget fica no layout autenticado. É ocultado nas telas de detalhes de clubes, competição e projetos; modais existentes aparecem acima dele.
- Para adicionar uma pergunta, inclua tópico, pergunta sugerida, sinônimos, resposta e `canView`; confira também a prioridade de sugestões por perfil.

## 7. Integrações e recursos complementares

- O runtime principal acessa Supabase diretamente. `API_URL`/`VITE_API_URL` ainda aparece em [`config.ts`](../src/config.ts), mas [`api.ts`](../src/services/api.ts) não o usa para as chamadas do app.
- [`import-clubes.mjs`](../scripts/import-clubes.mjs) e [`import-alunos.mjs`](../scripts/import-alunos.mjs) são utilitários separados: recebem um arquivo JSON e enviam registros ao endpoint Apps Script. Os comandos npm correspondentes aceitam o caminho após `--`, por exemplo `npm run import:clubes -- caminho/clubes.json`. Configure `VITE_API_URL` para esses scripts quando necessário.
- [`manifest.webmanifest`](../public/manifest.webmanifest) e os ícones definem metadados de instalação do app.
- [`main.jsx`](../src/main.jsx) importa os estilos atuais e os estilos legados; verifique ambos antes de alterar layout global.

## 8. Qualidade e manutenção

- ESLint: `npm run lint`.
- TypeScript: `npm run typecheck`; a configuração usa `strict`, `allowJs` e `noEmit`.
- Build de produção: `npm run build`.
- Não há runner/teste automatizado configurado atualmente.
- O projeto usa `.tsx` e `.jsx`; preserve o padrão e os contratos existentes ao adicionar módulos.
