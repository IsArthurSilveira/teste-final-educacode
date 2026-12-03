# Educacode

Painel web para acompanhar clubes, alunos, encontros, roteiros didáticos, competições, projetos e galeria.

## Tecnologias

React, TypeScript/JavaScript, Vite e Supabase.

## Executar localmente

Requisitos: Node.js 20+ e npm.

```bash
npm install
npm run dev
```

Comandos úteis: `npm run build`, `npm run lint` e `npm run typecheck`.

## Recursos

- Dashboard e gestão de clubes por UTEC.
- Roteiros didáticos, galeria, clubes de competição e projetos FIC/FECOM.
- Administração de usuários e controles do banco conforme o perfil.
- Edu: respostas locais e, opcionalmente, RAG com Ollama e API Python local.

## Documentação para desenvolvimento

Consulte a [Especificação técnica](docs/ESPECIFICACAO_TECNICA.md) para arquitetura, autenticação, permissões, dados, integrações e manutenção.

Os comandos de importação de clubes e alunos estão disponíveis como `npm run import:clubes` e `npm run import:alunos`.

Para configurar o backend local do Edu, consulte a [Especificação técnica](docs/ESPECIFICACAO_TECNICA.md#6-assistente-edu).
