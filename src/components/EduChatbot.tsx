import { useEffect, useRef, useState, type FormEvent } from 'react';
import { getEduAnswer, getEduSuggestions } from '../data/eduKnowledge';

interface EduChatbotProps {
  userRole: string;
}

interface ChatMessage {
  author: 'user' | 'edu';
  text: string;
}

export function EduChatbot({ userRole }: EduChatbotProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [showAllSuggestions, setShowAllSuggestions] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const transcriptEndRef = useRef<HTMLDivElement>(null);
  const suggestions = getEduSuggestions(userRole);
  const visibleSuggestions = showAllSuggestions ? suggestions : suggestions.slice(0, 5);

  useEffect(() => {
    if (isOpen) inputRef.current?.focus();
  }, [isOpen]);

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  function sendQuestion(question: string) {
    const text = question.trim();
    if (!text) return;

    setMessages((currentMessages) => [
      ...currentMessages,
      { author: 'user', text },
      { author: 'edu', text: getEduAnswer(text, userRole) },
    ]);
    setDraft('');
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    sendQuestion(draft);
  }

  return (
    <div className="edu-chatbot">
      {isOpen && (
        <section className="edu-chatbot__panel" role="dialog" aria-label="Conversa com o Edu">
          <header className="edu-chatbot__header">
            <div className="edu-chatbot__identity">
              <span className="edu-chatbot__avatar" aria-hidden="true">E</span>
              <div>
                <h2>Edu</h2>
                <p>Ajuda do Educacode</p>
              </div>
            </div>
            <button
              type="button"
              className="edu-chatbot__close"
              onClick={() => setIsOpen(false)}
              aria-label="Fechar conversa com o Edu"
            >
              <span className="material-symbols-rounded" aria-hidden="true">close</span>
            </button>
          </header>

          <div className="edu-chatbot__messages" aria-live="polite">
            {messages.length === 0 ? (
              <div className="edu-chatbot__welcome">
                <p>Oi! Sou o Edu. Posso orientar você sobre os recursos do Educacode disponíveis para o seu perfil.</p>
                <p>Escolha uma dúvida ou escreva sua pergunta. Minhas respostas usam uma base local de ajuda.</p>
              </div>
            ) : (
              messages.map((message, index) => (
                <p
                  className={`edu-chatbot__message edu-chatbot__message--${message.author}`}
                  key={`${message.author}-${index}`}
                >
                  {message.text}
                </p>
              ))
            )}
            <div className="edu-chatbot__suggestion-group">
              <h3>Perguntas rápidas</h3>
              <div className="edu-chatbot__suggestions" aria-label="Perguntas sugeridas">
                {visibleSuggestions.map((suggestion) => (
                  <button
                    type="button"
                    key={suggestion.id}
                    onClick={() => sendQuestion(suggestion.question)}
                  >
                    {suggestion.question}
                  </button>
                ))}
                {suggestions.length > 5 && (
                  <button
                    type="button"
                    className="edu-chatbot__more"
                    onClick={() => setShowAllSuggestions((showAll) => !showAll)}
                    aria-expanded={showAllSuggestions}
                  >
                    {showAllSuggestions ? 'Mostrar menos' : 'Ver outras perguntas'}
                  </button>
                )}
              </div>
            </div>
            <div ref={transcriptEndRef} />
          </div>

          <form className="edu-chatbot__form" onSubmit={handleSubmit}>
            <input
              ref={inputRef}
              type="text"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Escreva sua dúvida..."
              aria-label="Escreva sua dúvida para o Edu"
              maxLength={300}
            />
            <button type="submit" disabled={!draft.trim()} aria-label="Enviar pergunta">
              <span className="material-symbols-rounded" aria-hidden="true">send</span>
            </button>
          </form>
          <p className="edu-chatbot__note">Consulta local; sua pergunta não é enviada a uma API de IA.</p>
        </section>
      )}

      <button
        type="button"
        className="edu-chatbot__launcher"
        onClick={() => setIsOpen((open) => !open)}
        aria-expanded={isOpen}
        aria-label={isOpen ? 'Fechar Edu' : 'Abrir Edu, assistente de ajuda'}
      >
        <span className="material-symbols-rounded" aria-hidden="true">
          {isOpen ? 'close' : 'chat'}
        </span>
      </button>
    </div>
  );
}
