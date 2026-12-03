import { supabase } from './supabase';

export interface EduSource {
  source: string;
  heading: string;
}

export interface EduLocalAnswer {
  answer: string;
  sources: EduSource[];
}

interface EduChatResponse {
  answer?: unknown;
  sources?: unknown;
  detail?: unknown;
}

const EDU_API_URL = import.meta.env.VITE_EDU_API_URL?.trim().replace(/\/+$/, '') || '';

export function isEduRagEnabled(): boolean {
  return Boolean(EDU_API_URL);
}

export async function askEduLocal(question: string): Promise<EduLocalAnswer> {
  if (!EDU_API_URL) {
    throw new Error('A API local do Edu não está configurada.');
  }

  const { data, error } = await supabase.auth.getSession();
  if (error) {
    throw new Error('Não foi possível validar sua sessão do Educacode.');
  }
  const accessToken = data.session?.access_token;
  if (!accessToken) {
    throw new Error('Sua sessão expirou. Entre novamente no Educacode.');
  }

  let response: Response;
  try {
    response = await fetch(`${EDU_API_URL}/chat`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ question }),
    });
  } catch {
    throw new Error('Não consegui conectar ao backend local do Edu. Verifique se a API Python está em execução.');
  }

  let payload: EduChatResponse;
  try {
    payload = await response.json() as EduChatResponse;
  } catch {
    throw new Error('O backend do Edu retornou uma resposta inválida.');
  }

  if (!response.ok) {
    const detail = typeof payload.detail === 'string' ? payload.detail : 'Falha ao consultar o Edu local.';
    throw new Error(detail);
  }
  if (typeof payload.answer !== 'string' || !payload.answer.trim()) {
    throw new Error('O backend do Edu não retornou uma resposta válida.');
  }

  const sources = Array.isArray(payload.sources)
    ? payload.sources.filter((source): source is EduSource => (
      Boolean(source) &&
      typeof source === 'object' &&
      'source' in source &&
      typeof source.source === 'string' &&
      'heading' in source &&
      typeof source.heading === 'string'
    ))
    : [];
  return { answer: payload.answer, sources };
}
