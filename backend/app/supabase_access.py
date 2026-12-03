import asyncio
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException

from .analytics import build_analytics_snapshot
from .config import SUPABASE_PUBLISHABLE_KEY, SUPABASE_URL


@dataclass(frozen=True)
class UserProfile:
    access: str
    user_type: str
    utec_id: str | None
    view_all_utecs: bool

    @property
    def is_global(self) -> bool:
        return self.access == "superadmin" or (
            self.access == "administrador"
            and (
                self.view_all_utecs
                or self.user_type in {"global", "administrador", "superadmin"}
            )
        )


def _normalize(value: Any) -> str:
    text = unicodedata.normalize("NFD", str(value or "").strip().lower())
    return "".join(char for char in text if unicodedata.category(char) != "Mn")


def scoped_count_params(entity: str, profile: UserProfile) -> dict[str, str]:
    entities = {
        "count_clubs": "clubes",
        "count_schools": "clubes",
        "count_students": "alunos",
        "count_competition_clubs": "clubes_competicao",
        "count_projects": "projetos_fic_fecom",
    }
    if entity not in entities:
        raise HTTPException(status_code=400, detail="Consulta de dados não permitida.")

    if entity == "count_schools":
        params = {"select": "escola"}
    elif entity == "count_students":
        params = {"select": "id,clubes!inner(id_utec)"}
    else:
        params = {"select": "id"}

    if not profile.is_global:
        if not profile.utec_id or not profile.utec_id.isdecimal():
            raise HTTPException(
                status_code=403,
                detail="Seu perfil não possui uma UTEC definida para consultar os totais.",
            )
        if entity == "count_students":
            params["clubes.id_utec"] = f"eq.{profile.utec_id}"
        else:
            params["id_utec"] = f"eq.{profile.utec_id}"
    return params


async def _supabase_request(
    method: str,
    path: str,
    token: str,
    *,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise HTTPException(
            status_code=503,
            detail="Configure SUPABASE_URL e SUPABASE_PUBLISHABLE_KEY no backend/.env.",
        )

    request_headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Authorization": f"Bearer {token}",
    }
    request_headers.update(headers or {})
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.request(
                method,
                f"{SUPABASE_URL}{path}",
                params=params,
                headers=request_headers,
            )
    except httpx.HTTPError as error:
        raise HTTPException(status_code=503, detail="Não foi possível acessar o Supabase.") from error
    return response


async def get_user_profile(token: str) -> UserProfile:
    auth_response = await _supabase_request("GET", "/auth/v1/user", token)
    if auth_response.status_code != 200:
        raise HTTPException(status_code=401, detail="Sessão inválida ou expirada.")

    email = auth_response.json().get("email")
    if not email:
        raise HTTPException(status_code=401, detail="A sessão não possui um e-mail autenticado.")

    profile_response = await _supabase_request(
        "GET",
        "/rest/v1/usuarios",
        token,
        params={
            "select": "acesso,tipo_usuario,id_utec,ver_todas_utecs",
            "email": f"eq.{email}",
            "limit": "1",
        },
    )
    if profile_response.status_code != 200:
        raise HTTPException(status_code=503, detail="Não foi possível consultar o perfil no Supabase.")

    rows = profile_response.json()
    if not rows:
        raise HTTPException(status_code=403, detail="O usuário autenticado não possui perfil no Educacode.")

    profile = rows[0]
    access = _normalize(profile.get("acesso"))
    if access not in {"superadmin", "administrador", "editor", "leitor"}:
        raise HTTPException(status_code=403, detail="O perfil do usuário não é reconhecido.")

    return UserProfile(
        access=access,
        user_type=_normalize(profile.get("tipo_usuario")),
        utec_id=str(profile["id_utec"]) if profile.get("id_utec") is not None else None,
        view_all_utecs=profile.get("ver_todas_utecs") is True,
    )


async def get_scoped_count(entity: str, profile: UserProfile, token: str) -> int:
    tables = {
        "count_clubs": "clubes",
        "count_schools": "clubes",
        "count_students": "alunos",
        "count_competition_clubs": "clubes_competicao",
        "count_projects": "projetos_fic_fecom",
    }
    table = tables.get(entity)
    if not table:
        raise HTTPException(status_code=400, detail="Consulta de dados não permitida.")

    if entity == "count_schools":
        return await _count_unique_schools(profile, token)

    response = await _supabase_request(
        "GET",
        f"/rest/v1/{table}",
        token,
        params=scoped_count_params(entity, profile),
        headers={"Prefer": "count=exact", "Range": "0-0"},
    )
    if response.status_code not in {200, 206}:
        raise HTTPException(status_code=503, detail="Não foi possível consultar os totais no Supabase.")

    content_range = response.headers.get("content-range", "")
    total = content_range.rsplit("/", 1)[-1]
    if not total.isdigit():
        raise HTTPException(status_code=502, detail="O Supabase não retornou a contagem esperada.")
    return int(total)


async def _count_unique_schools(profile: UserProfile, token: str) -> int:
    schools: set[str] = set()
    offset = 0
    page_size = 1000
    params = scoped_count_params("count_schools", profile)

    while True:
        response = await _supabase_request(
            "GET",
            "/rest/v1/clubes",
            token,
            params=params,
            headers={
                "Range-Unit": "items",
                "Range": f"{offset}-{offset + page_size - 1}",
            },
        )
        if response.status_code not in {200, 206}:
            raise HTTPException(status_code=503, detail="Não foi possível consultar as escolas no Supabase.")

        rows = response.json()
        if not isinstance(rows, list):
            raise HTTPException(status_code=502, detail="O Supabase retornou uma lista de escolas inválida.")
        for row in rows:
            if not isinstance(row, dict):
                continue
            school = " ".join(str(row.get("escola") or "").split())
            if school:
                schools.add(_normalize(school))

        if len(rows) < page_size:
            return len(schools)
        offset += page_size


async def _fetch_all_rows(
    table: str,
    token: str,
    params: dict[str, str],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    page_size = 1000

    while True:
        response = await _supabase_request(
            "GET",
            f"/rest/v1/{table}",
            token,
            params=params,
            headers={
                "Range-Unit": "items",
                "Range": f"{offset}-{offset + page_size - 1}",
            },
        )
        if response.status_code not in {200, 206}:
            raise HTTPException(
                status_code=503,
                detail=f"Não foi possível consultar os indicadores de {table} no Supabase.",
            )
        page = response.json()
        if not isinstance(page, list) or any(not isinstance(row, dict) for row in page):
            raise HTTPException(status_code=502, detail=f"O Supabase retornou dados inválidos para {table}.")

        rows.extend(page)
        if len(page) < page_size:
            return rows
        offset += page_size


async def get_analytics_snapshot(profile: UserProfile, token: str) -> dict[str, Any]:
    clubs_params = {"select": "id,status,id_utec", "order": "id.asc"}
    meetings_params = {"select": "id,id_clube,status", "order": "id.asc"}
    competition_params = {"select": "id,status,id_utec", "order": "id.asc"}
    competition_meetings_params = {
        "select": "id,id_clube_competicao,status",
        "order": "id.asc",
    }
    projects_params = {"select": "id,status,id_utec", "order": "id.asc"}

    if not profile.is_global:
        if not profile.utec_id or not profile.utec_id.isdecimal():
            raise HTTPException(
                status_code=403,
                detail="Seu perfil não possui uma UTEC definida para gerar indicadores.",
            )
        utec_filter = f"eq.{profile.utec_id}"
        clubs_params["id_utec"] = utec_filter
        meetings_params["select"] = "id,id_clube,status,clubes!inner(id_utec)"
        meetings_params["clubes.id_utec"] = utec_filter
        competition_params["id_utec"] = utec_filter
        competition_meetings_params["select"] = (
            "id,id_clube_competicao,status,clubes_competicao!inner(id_utec)"
        )
        competition_meetings_params["clubes_competicao.id_utec"] = utec_filter
        projects_params["id_utec"] = utec_filter

    clubs, meetings, competition_clubs, competition_meetings, projects = await asyncio.gather(
        _fetch_all_rows("clubes", token, clubs_params),
        _fetch_all_rows("encontros", token, meetings_params),
        _fetch_all_rows("clubes_competicao", token, competition_params),
        _fetch_all_rows("encontros_competicao", token, competition_meetings_params),
        _fetch_all_rows("projetos_fic_fecom", token, projects_params),
    )
    utecs = await _fetch_all_rows(
        "utecs",
        token,
        {"select": "id,nome", "order": "nome.asc"},
    ) if profile.is_global else None

    return build_analytics_snapshot(
        clubs=clubs,
        meetings=meetings,
        competition_clubs=competition_clubs,
        competition_meetings=competition_meetings,
        projects=projects,
        utecs=utecs,
        is_global=profile.is_global,
    )
