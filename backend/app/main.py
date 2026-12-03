from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import ALLOWED_ORIGINS
from .ollama import classify_question, generate_analytical_answer, generate_answer
from .rag import retrieve
from .supabase_access import UserProfile, get_analytics_snapshot, get_scoped_count, get_user_profile

app = FastAPI(title="Edu Local RAG", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=300)


class Source(BaseModel):
    source: str
    heading: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source] = Field(default_factory=list)


async def authenticated_user(
    authorization: Annotated[str | None, Header()] = None,
) -> tuple[UserProfile, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Envie uma sessão válida do Educacode.")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Envie uma sessão válida do Educacode.")
    return await get_user_profile(token), token


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    user: Annotated[tuple[UserProfile, str], Depends(authenticated_user)],
) -> ChatResponse:
    profile, token = user
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Digite uma pergunta.")

    intent = await classify_question(question)
    if intent == "analyze_bottlenecks":
        snapshot = await get_analytics_snapshot(profile, token)
        return ChatResponse(
            answer=await generate_analytical_answer(question, snapshot),
        )

    if intent == "restricted_database":
        if profile.access != "superadmin":
            return ChatResponse(
                answer="Não encontrei orientações disponíveis para o seu perfil. Posso ajudar com outros processos do Educacode."
            )
        return ChatResponse(
            answer=(
                "O controle do banco é exclusivo do Admin Supremo. Acesse Banco de Dados "
                "pelo menu de administração; o acesso à tela exige confirmar a senha."
            )
        )
    if intent == "restricted_user_management":
        if profile.access not in {"administrador", "superadmin"}:
            return ChatResponse(
                answer="Não encontrei orientações disponíveis para o seu perfil. Posso ajudar com outros processos do Educacode."
            )
        return ChatResponse(
            answer=(
                "Acesse Gerenciamento no menu para administrar usuários. As ações "
                "disponíveis dependem do seu nível de administrador."
            )
        )

    entity_names = {
        "count_clubs": "clubes",
        "count_schools": "escolas",
        "count_students": "alunos cadastrados nos clubes regulares",
        "count_competition_clubs": "clubes de competição",
        "count_projects": "projetos FIC/FECOM",
    }
    if intent in entity_names:
        count = await get_scoped_count(intent, profile, token)
        if intent == "count_schools":
            return ChatResponse(
                answer=(
                    f"Há {count} escolas com clubes cadastrados "
                    f"{'no Educacode' if profile.is_global else 'na sua UTEC'}."
                )
            )
        scope_description = "no Educacode" if profile.is_global else "na sua UTEC"
        return ChatResponse(
            answer=f"Há {count} {entity_names[intent]} {scope_description}.",
        )

    chunks = await retrieve(question)
    if not chunks:
        return ChatResponse(
            answer=(
                "Não encontrei essa informação no guia local do Educacode. "
                "Tente perguntar sobre clubes, alunos, encontros, roteiros, galeria, "
                "competição ou projetos."
            )
        )

    context = "\n\n".join(
        f"[{chunk['source']} — {chunk['heading']}]\n{chunk['text']}"
        for chunk in chunks
    )
    answer = await generate_answer(question, context)
    return ChatResponse(
        answer=answer,
        sources=[
            Source(source=chunk["source"], heading=chunk["heading"])
            for chunk in chunks
        ],
    )
