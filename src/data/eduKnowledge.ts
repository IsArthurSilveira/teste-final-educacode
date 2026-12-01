import {
  canAccessDatabase,
  canCreateAluno,
  canCreateClub,
  canCreateEncontro,
  canManageMaterials,
  canManageUsers,
  canUploadMedia,
} from '../utils/permissions';

interface EduHelpTopic {
  id: string;
  question: string;
  keywords: string[];
  answer: string;
  canView: (userRole: unknown) => boolean;
}

const helpTopics: EduHelpTopic[] = [
  {
    id: 'find-club',
    question: 'Como encontro um clube?',
    keywords: ['buscar clube', 'encontrar clube', 'consultar clube', 'ver clubes', 'painel de clubes'],
    answer: 'Abra “Clubes” no menu para consultar a lista. Use a busca e os filtros para localizar um clube. Ao selecioná-lo, você pode abrir os detalhes.',
    canView: () => true,
  },
  {
    id: 'create-club',
    question: 'Como cadastro um clube?',
    keywords: ['cadastrar clube', 'criar clube', 'novo clube', 'adicionar clube'],
    answer: 'No menu “Clubes”, escolha “Cadastrar Clube Agora”. Preencha as informações solicitadas e salve. O perfil Editor só pode gerenciar clubes da UTEC vinculada à conta.',
    canView: canCreateClub,
  },
  {
    id: 'create-student',
    question: 'Como adiciono um aluno a um clube?',
    keywords: ['adicionar aluno', 'cadastrar aluno', 'novo aluno', 'aluno no clube', 'inscrever aluno', 'matricular aluno'],
    answer: 'Abra “Clubes”, selecione o clube desejado e, na tela de detalhes, use “Adicionar Aluno”. Preencha os dados e salve. A opção depende das permissões do seu perfil.',
    canView: canCreateAluno,
  },
  {
    id: 'record-meeting',
    question: 'Como registro um encontro?',
    keywords: ['registrar encontro', 'novo encontro', 'registrar aula', 'encontro do clube'],
    answer: 'Abra o clube pela lista de “Clubes” e, na tela de detalhes, escolha “Novo Encontro”. Informe os dados do encontro e salve.',
    canView: canCreateEncontro,
  },
  {
    id: 'view-roteiro',
    question: 'Como consulto um roteiro didático?',
    keywords: ['roteiro', 'roteiros', 'plano de aula', 'material didatico'],
    answer: 'Abra “Roteiros” no menu, escolha o módulo ou use a busca e selecione “Ver Roteiro” para consultar o material.',
    canView: () => true,
  },
  {
    id: 'manage-roteiro',
    question: 'Como cadastro ou edito um roteiro?',
    keywords: ['editar roteiro', 'cadastrar roteiro', 'criar roteiro', 'gerenciar roteiro'],
    answer: 'Acesse “Roteiros”. As opções de cadastro, edição e exclusão são disponibilizadas para administradores.',
    canView: canManageMaterials,
  },
  {
    id: 'view-gallery',
    question: 'Como acesso a galeria?',
    keywords: ['galeria', 'fotos', 'fotografias', 'imagens'],
    answer: 'Abra “Galeria” no menu para consultar as fotos e os projetos disponíveis.',
    canView: () => true,
  },
  {
    id: 'upload-gallery',
    question: 'Como envio uma foto para a galeria?',
    keywords: ['enviar foto', 'adicionar foto', 'subir foto', 'enviar imagem'],
    answer: 'Na tela “Galeria”, use a opção de envio de foto e preencha as informações solicitadas. O envio depende das permissões do seu perfil.',
    canView: canUploadMedia,
  },
  {
    id: 'competitions',
    question: 'Onde consulto os clubes de competição?',
    keywords: ['competicao', 'competições', 'clube de competição', 'clubes de competição'],
    answer: 'Abra “Competição” no menu para consultar os clubes e as informações disponíveis para o seu perfil.',
    canView: () => true,
  },
  {
    id: 'projects',
    question: 'Onde consulto os projetos FIC e FECOM?',
    keywords: ['projeto', 'projetos', 'fic', 'fecom'],
    answer: 'Abra “Projetos” no menu para consultar os projetos FIC e FECOM disponíveis para o seu perfil.',
    canView: () => true,
  },
  {
    id: 'users',
    question: 'Como gerencio usuários?',
    keywords: ['gerenciar usuarios', 'gerenciamento de usuarios', 'criar usuario', 'editar usuario', 'acesso de usuario'],
    answer: 'Abra “Gerenciamento” no menu para administrar usuários. As ações disponíveis variam conforme o nível de administrador.',
    canView: canManageUsers,
  },
  {
    id: 'database',
    question: 'Como funciona o banco de dados?',
    keywords: ['banco de dados', 'configurar banco', 'conexao com banco', 'supabase', 'banco'],
    answer: 'Acesse “Banco de Dados” pelo menu de administração para consultar a conexão e as ferramentas disponíveis. Essa área é exclusiva do Admin Supremo; revise as configurações antes de salvá-las.',
    canView: canAccessDatabase,
  },
];

function normalizeText(value: string): string {
  return value
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function getTopicScore(topic: EduHelpTopic, query: string): number {
  const keywordScore = topic.keywords.reduce((score, keyword) => {
    const normalizedKeyword = normalizeText(keyword);
    const words = normalizedKeyword.split(' ');
    const matches =
      query.includes(normalizedKeyword) ||
      words.every((word) => ` ${query} `.includes(` ${word} `));
    return matches ? Math.max(score, normalizedKeyword.length) : score;
  }, 0);
  const normalizedQuestion = normalizeText(topic.question);
  return query.includes(normalizedQuestion)
    ? Math.max(keywordScore, normalizedQuestion.length)
    : keywordScore;
}

export function getEduSuggestions(userRole: unknown): EduHelpTopic[] {
  const priorityIds = canAccessDatabase(userRole)
    ? ['database', 'users', 'create-club', 'create-student', 'view-roteiro']
    : canManageUsers(userRole)
      ? ['users', 'create-club', 'create-student', 'view-roteiro', 'view-gallery']
      : canCreateClub(userRole)
        ? ['create-club', 'create-student', 'record-meeting', 'view-roteiro', 'find-club']
        : ['find-club', 'view-roteiro', 'view-gallery', 'competitions', 'projects'];
  const availableTopics = helpTopics.filter((topic) => topic.canView(userRole));
  const prioritizedTopics = priorityIds
    .map((id) => availableTopics.find((topic) => topic.id === id))
    .filter((topic): topic is EduHelpTopic => Boolean(topic));
  const prioritizedIds = new Set(prioritizedTopics.map((topic) => topic.id));

  return [
    ...prioritizedTopics,
    ...availableTopics.filter((topic) => !prioritizedIds.has(topic.id)),
  ];
}

export function getEduAnswer(question: string, userRole: unknown): string {
  const query = normalizeText(question);
  if (!query) return 'Digite uma dúvida para eu tentar ajudar.';

  const matches = helpTopics
    .map((topic) => ({ topic, score: getTopicScore(topic, query) }))
    .filter(({ score }) => score > 0)
    .sort((left, right) => right.score - left.score);
  const bestMatch = matches[0];

  if (!bestMatch) {
    return 'Ainda não encontrei essa orientação na minha base de ajuda. Tente perguntar sobre clubes, alunos, encontros, roteiros, galeria, competição ou projetos.';
  }

  if (!bestMatch.topic.canView(userRole)) {
    return 'Não tenho orientações sobre esse tema disponíveis para o seu perfil. Posso ajudar com outros processos do Educacode.';
  }

  return bestMatch.topic.answer;
}
