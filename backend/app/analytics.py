import unicodedata
from collections import Counter, defaultdict
from typing import Any


def _normalized(value: Any) -> str:
    text = unicodedata.normalize("NFD", str(value or "").strip().lower())
    return "".join(character for character in text if unicodedata.category(character) != "Mn")


def _status(value: Any) -> str:
    normalized = _normalized(value)
    if "andamento" in normalized:
        return "em andamento"
    if "conclu" in normalized or normalized == "feito":
        return "concluído"
    return "pendente"


def _status_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(_status(row.get("status")) for row in rows)
    return {
        "pendente": counts.get("pendente", 0),
        "em_andamento": counts.get("em andamento", 0),
        "concluido": counts.get("concluído", 0),
    }


def _percentage(part: int, total: int) -> float:
    return round(part * 100 / total, 1) if total else 0


def _utec_key(row: dict[str, Any]) -> str:
    value = row.get("id_utec")
    return str(value) if value is not None else ""


def build_analytics_snapshot(
    *,
    clubs: list[dict[str, Any]],
    meetings: list[dict[str, Any]],
    competition_clubs: list[dict[str, Any]],
    competition_meetings: list[dict[str, Any]],
    projects: list[dict[str, Any]],
    utecs: list[dict[str, Any]] | None = None,
    is_global: bool,
) -> dict[str, Any]:
    meetings_per_club = Counter(str(row.get("id_clube")) for row in meetings if row.get("id_clube") is not None)
    training_per_club = Counter(
        str(row.get("id_clube_competicao"))
        for row in competition_meetings
        if row.get("id_clube_competicao") is not None
    )
    clubs_without_meetings = sum(
        1 for row in clubs
        if row.get("id") is not None and not meetings_per_club[str(row["id"])]
    )
    competition_without_training = sum(
        1 for row in competition_clubs
        if row.get("id") is not None and not training_per_club[str(row["id"])]
    )

    snapshot: dict[str, Any] = {
        "escopo": "global" if is_global else "UTEC do usuário",
        "observacao": (
            "Retrato atual dos registros; não há histórico de snapshots para medir tendências."
        ),
        "clubes_regulares": {
            "total": len(clubs),
            "por_status": _status_counts(clubs),
            "sem_encontros_registrados": clubs_without_meetings,
            "percentual_sem_encontros": _percentage(clubs_without_meetings, len(clubs)),
        },
        "clubes_competicao": {
            "total": len(competition_clubs),
            "por_status": _status_counts(competition_clubs),
            "sem_treinos_registrados": competition_without_training,
            "percentual_sem_treinos": _percentage(competition_without_training, len(competition_clubs)),
        },
        "projetos_fic_fecom": {
            "total": len(projects),
            "por_status": _status_counts(projects),
        },
    }

    if is_global:
        utec_names = {
            str(row.get("id")): str(row.get("nome") or "UTEC sem nome")
            for row in (utecs or [])
            if row.get("id") is not None
        }
        by_utec: dict[str, dict[str, int]] = defaultdict(
            lambda: {
                "clubes_regulares": 0,
                "clubes_competicao": 0,
                "projetos_fic_fecom": 0,
            }
        )
        for rows, key in (
            (clubs, "clubes_regulares"),
            (competition_clubs, "clubes_competicao"),
            (projects, "projetos_fic_fecom"),
        ):
            for row in rows:
                by_utec[_utec_key(row)][key] += 1

        snapshot["por_utec"] = [
            {
                "utec": utec_names.get(utec_id, "Sem UTEC vinculada"),
                **counts,
            }
            for utec_id, counts in sorted(
                by_utec.items(),
                key=lambda item: (utec_names.get(item[0], ""), item[0]),
            )
        ]
    return snapshot
