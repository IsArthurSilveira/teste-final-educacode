import asyncio
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.main import ChatRequest, authenticated_user, chat, health
from fastapi import HTTPException
from app.analytics import build_analytics_snapshot
from app.ollama import detect_count_intent, is_analytical_question
from app.rag import _chunks_from_markdown
from app.supabase_access import UserProfile, get_analytics_snapshot, scoped_count_params


class ChunkMarkdownTests(unittest.TestCase):
    def test_chunks_preserve_heading_and_source(self) -> None:
        chunks = _chunks_from_markdown(
            Path("guia.md"),
            "# Guia\n\nTexto inicial.\n\n## Clubes\n\nComo consultar clubes.",
        )

        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["heading"], "Guia")
        self.assertEqual(chunks[1]["heading"], "Clubes")
        self.assertTrue(all(chunk["source"] == "guia.md" for chunk in chunks))

    def test_long_paragraph_is_split_into_bounded_chunks(self) -> None:
        chunks = _chunks_from_markdown(Path("guia.md"), "# Ajuda\n\n" + ("palavra " * 400), max_chars=120)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk["text"]) <= 120 for chunk in chunks))


class UserScopeTests(unittest.TestCase):
    def test_superadmin_has_global_scope(self) -> None:
        profile = UserProfile("superadmin", "utec", "12", False)
        self.assertTrue(profile.is_global)

    def test_editor_is_limited_to_utec(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        self.assertFalse(profile.is_global)

    def test_standard_admin_is_global_only_when_profile_allows_it(self) -> None:
        scoped_admin = UserProfile("administrador", "utec", "12", False)
        global_admin = UserProfile("administrador", "global", None, False)
        self.assertFalse(scoped_admin.is_global)
        self.assertTrue(global_admin.is_global)

    def test_scoped_user_query_is_filtered_by_utec(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        self.assertEqual(
            scoped_count_params("count_clubs", profile),
            {"select": "id", "id_utec": "eq.12"},
        )

    def test_scoped_student_count_uses_club_utec_relation(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        self.assertEqual(
            scoped_count_params("count_students", profile),
            {"select": "id,clubes!inner(id_utec)", "clubes.id_utec": "eq.12"},
        )

    def test_school_count_queries_school_names_not_club_rows(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        self.assertEqual(
            scoped_count_params("count_schools", profile),
            {"select": "escola", "id_utec": "eq.12"},
        )

    def test_global_query_omits_utec_filter(self) -> None:
        profile = UserProfile("superadmin", "global", None, True)
        self.assertEqual(scoped_count_params("count_projects", profile), {"select": "id"})

    def test_unsupported_entity_is_rejected(self) -> None:
        with self.assertRaises(HTTPException) as error:
            scoped_count_params("list_students", UserProfile("superadmin", "global", None, True))
        self.assertEqual(error.exception.status_code, 400)

    def test_scoped_user_without_numeric_utec_is_rejected(self) -> None:
        profile = UserProfile("editor", "utec", "1,or(id.gte.0)", False)
        with self.assertRaises(HTTPException) as error:
            scoped_count_params("count_clubs", profile)
        self.assertEqual(error.exception.status_code, 403)


class EduApiTests(unittest.TestCase):
    def test_health_endpoint_is_available(self) -> None:
        self.assertEqual(asyncio.run(health()), {"status": "ok"})

    def test_chat_requires_a_bearer_session(self) -> None:
        with self.assertRaises(HTTPException) as error:
            asyncio.run(authenticated_user(None))
        self.assertEqual(error.exception.status_code, 401)

    def test_chat_returns_scoped_database_aggregate_only(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        with (
            patch("app.main.classify_question", new=AsyncMock(return_value="count_clubs")),
            patch("app.main.get_scoped_count", new=AsyncMock(return_value=3)) as count_query,
        ):
            response = asyncio.run(
                chat(ChatRequest(question="Quantos clubes temos?"), (profile, "test-token"))
            )

        self.assertEqual(response.answer, "Há 3 clubes na sua UTEC.")
        self.assertEqual(response.sources, [])
        count_query.assert_awaited_once_with("count_clubs", profile, "test-token")

    def test_chat_routes_school_count_to_school_query(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        with (
            patch("app.main.classify_question", new=AsyncMock(return_value="count_schools")),
            patch("app.main.get_scoped_count", new=AsyncMock(return_value=4)) as count_query,
        ):
            response = asyncio.run(
                chat(ChatRequest(question="qual a quantidade de escolas cadastradas"), (profile, "token"))
            )

        self.assertIn("4 escolas", response.answer)
        count_query.assert_awaited_once_with("count_schools", profile, "token")

    def test_chat_routes_student_count_to_student_query(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        with (
            patch("app.main.classify_question", new=AsyncMock(return_value="count_students")),
            patch("app.main.get_scoped_count", new=AsyncMock(return_value=28)) as count_query,
        ):
            response = asyncio.run(
                chat(ChatRequest(question="qual o quantitativo de alunos no educacode"), (profile, "token"))
            )

        self.assertIn("28 alunos cadastrados", response.answer)
        count_query.assert_awaited_once_with("count_students", profile, "token")

    def test_chat_generates_analysis_from_scoped_aggregates(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        snapshot = {"escopo": "UTEC do usuário", "clubes_regulares": {"total": 3}}
        with (
            patch("app.main.classify_question", new=AsyncMock(return_value="analyze_bottlenecks")),
            patch("app.main.get_analytics_snapshot", new=AsyncMock(return_value=snapshot)) as get_snapshot,
            patch("app.main.generate_analytical_answer", new=AsyncMock(return_value="Há um ponto para investigar.")) as generate,
        ):
            response = asyncio.run(
                chat(ChatRequest(question="Quais gargalos devo analisar?"), (profile, "token"))
            )

        self.assertEqual(response.answer, "Há um ponto para investigar.")
        get_snapshot.assert_awaited_once_with(profile, "token")
        generate.assert_awaited_once_with("Quais gargalos devo analisar?", snapshot)

    def test_database_help_is_hidden_from_non_superadmins(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        with (
            patch("app.main.classify_question", new=AsyncMock(return_value="restricted_database")),
            patch("app.main.get_scoped_count", new=AsyncMock()) as count_query,
        ):
            response = asyncio.run(
                chat(ChatRequest(question="Como funciona o banco de dados?"), (profile, "test-token"))
            )

        self.assertNotIn("banco", response.answer.lower())
        count_query.assert_not_awaited()

    def test_database_help_is_available_to_superadmin(self) -> None:
        profile = UserProfile("superadmin", "global", None, True)
        with patch("app.main.classify_question", new=AsyncMock(return_value="restricted_database")):
            response = asyncio.run(
                chat(ChatRequest(question="Como funciona o banco de dados?"), (profile, "test-token"))
            )

        self.assertIn("Admin Supremo", response.answer)


class CountIntentTests(unittest.TestCase):
    def test_school_quantity_is_not_misclassified_as_club_count(self) -> None:
        intent = detect_count_intent("qual a quantidade de escolas cadastradas")
        self.assertEqual(intent, "count_schools")

    def test_student_total_is_not_misclassified_as_club_count(self) -> None:
        intent = detect_count_intent("qual o quantitativo de alunos no educacode")
        self.assertEqual(intent, "count_students")

    def test_competition_and_project_counts_are_specific(self) -> None:
        self.assertEqual(detect_count_intent("quantos clubes de competição temos?"), "count_competition_clubs")
        self.assertEqual(detect_count_intent("qual o total de projetos FIC?"), "count_projects")

    def test_non_count_question_uses_knowledge_search(self) -> None:
        self.assertIsNone(detect_count_intent("como faço para cadastrar um aluno?"))

    def test_analysis_question_is_detected_before_count_intents(self) -> None:
        self.assertTrue(is_analytical_question("Quais são os principais gargalos do sistema?"))


class AnalyticsSnapshotTests(unittest.TestCase):
    def test_snapshot_calculates_activity_and_status_aggregates(self) -> None:
        snapshot = build_analytics_snapshot(
            clubs=[
                {"id": 1, "id_utec": 5, "status": "EM ANDAMENTO"},
                {"id": 2, "id_utec": 5, "status": "PENDENTE"},
            ],
            meetings=[{"id_clube": 1}],
            competition_clubs=[
                {"id": "team-1", "id_utec": 5, "status": "em_andamento"},
                {"id": "team-2", "id_utec": 5, "status": "concluido"},
            ],
            competition_meetings=[{"id_clube_competicao": "team-1"}],
            projects=[{"id_utec": 5, "status": "pendente"}],
            is_global=False,
        )

        self.assertEqual(snapshot["clubes_regulares"]["sem_encontros_registrados"], 1)
        self.assertEqual(snapshot["clubes_regulares"]["percentual_sem_encontros"], 50.0)
        self.assertEqual(snapshot["clubes_competicao"]["sem_treinos_registrados"], 1)
        self.assertEqual(snapshot["clubes_regulares"]["por_status"]["em_andamento"], 1)
        self.assertNotIn("por_utec", snapshot)

    def test_analytics_fetch_applies_utec_filter_to_each_data_area(self) -> None:
        profile = UserProfile("editor", "utec", "12", False)
        expected_tables = {
            "clubes",
            "encontros",
            "clubes_competicao",
            "encontros_competicao",
            "projetos_fic_fecom",
        }

        async def fake_fetch(table: str, token: str, params: dict[str, str]) -> list[dict[str, object]]:
            return []

        with patch("app.supabase_access._fetch_all_rows", new=AsyncMock(side_effect=fake_fetch)) as fetch:
            snapshot = asyncio.run(get_analytics_snapshot(profile, "token"))

        self.assertEqual(snapshot["escopo"], "UTEC do usuário")
        calls_by_table = {call.args[0]: call.args[2] for call in fetch.await_args_list}
        self.assertEqual(set(calls_by_table), expected_tables)
        self.assertEqual(calls_by_table["clubes"]["id_utec"], "eq.12")
        self.assertEqual(calls_by_table["encontros"]["clubes.id_utec"], "eq.12")
        self.assertEqual(calls_by_table["clubes_competicao"]["id_utec"], "eq.12")
        self.assertEqual(calls_by_table["encontros_competicao"]["clubes_competicao.id_utec"], "eq.12")
        self.assertEqual(calls_by_table["projetos_fic_fecom"]["id_utec"], "eq.12")

    def test_global_analytics_adds_utec_breakdown(self) -> None:
        profile = UserProfile("superadmin", "global", None, True)

        async def fake_fetch(table: str, token: str, params: dict[str, str]) -> list[dict[str, object]]:
            if table == "utecs":
                return [{"id": 5, "nome": "UTEC Central"}]
            if table == "clubes":
                return [{"id": 1, "id_utec": 5, "status": "concluido"}]
            return []

        with patch("app.supabase_access._fetch_all_rows", new=AsyncMock(side_effect=fake_fetch)):
            snapshot = asyncio.run(get_analytics_snapshot(profile, "token"))

        self.assertEqual(snapshot["por_utec"][0]["utec"], "UTEC Central")
        self.assertEqual(snapshot["por_utec"][0]["clubes_regulares"], 1)


if __name__ == "__main__":
    unittest.main()
