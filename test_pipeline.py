import unittest
from unittest.mock import Mock, patch

from architecture_detector import detect_architecture, get_manifest_data
from code_analyzer import analyze_repository_files
from code_parser import analyze_source_file
from github_service import file_priority, get_multiple_file_contents
from github_service import get_repository_tree
from repository_analyzer import analyze_repository_structure


class ArchitectureDetectionTests(unittest.TestCase):
    def test_react_next_project_is_detected_from_package_manifest(self):
        files = [
            {
                "path": "package.json",
                "content": '{"dependencies":{"react":"^19","next":"^15"}}',
            },
            {"path": "app/page.tsx", "content": "export default function Page() {}"},
        ]

        result = detect_architecture(files)

        self.assertEqual(result["project_type"], "Frontend")
        self.assertEqual(
            {framework["name"] for framework in result["frameworks"]},
            {"React", "Next.js"},
        )
        self.assertTrue(all(framework["evidence"] for framework in result["frameworks"]))
        self.assertEqual(result["entry_points"][0]["category"], "Next.js")

    def test_fastapi_project_and_dependency_names_are_normalized(self):
        files = [
            {
                "path": "requirements.txt",
                "content": "FastAPI[standard]>=0.115\nUvicorn>=0.30\n",
            },
            {"path": "app/main.py", "content": "app = None"},
        ]

        result = detect_architecture(files)

        self.assertEqual(result["project_type"], "Backend")
        self.assertIn("fastapi", get_manifest_data(files))
        self.assertEqual(result["frameworks"][0]["name"], "FastAPI")
        self.assertEqual(result["entry_points"][0]["category"], "Python")

    def test_pyproject_poetry_dependencies_are_supported(self):
        result = detect_architecture([{
            "path": "pyproject.toml",
            "content": (
                '[tool.poetry.dependencies]\n'
                'python = "^3.12"\n'
                'Django = "^5.1"\n'
            ),
        }])

        self.assertEqual(result["project_type"], "Backend")
        self.assertEqual(result["frameworks"][0]["name"], "Django")

    def test_full_stack_project_uses_frontend_and_backend_evidence(self):
        files = [{
            "path": "package.json",
            "content": '{"dependencies":{"react":"^19","express":"^5"}}',
        }]

        result = detect_architecture(files)

        self.assertEqual(result["project_type"], "Full-stack")
        self.assertEqual(
            {framework["name"] for framework in result["frameworks"]},
            {"React", "Express"},
        )

    def test_multiple_nested_manifests_are_combined(self):
        files = [
            {
                "path": "web/package.json",
                "content": '{"dependencies":{"react":"^19"}}',
            },
            {
                "path": "api/requirements.txt",
                "content": "FastAPI[standard]>=0.110\n",
            },
        ]

        result = detect_architecture(files)

        self.assertEqual(result["project_type"], "Full-stack")
        self.assertEqual(result["dependency_count"], 2)
        self.assertEqual(
            {framework["name"] for framework in result["frameworks"]},
            {"React", "FastAPI"},
        )

    def test_unrecognized_dependencies_do_not_invent_frameworks(self):
        result = detect_architecture([{
            "path": "package.json",
            "content": '{"dependencies":{"left-pad":"1.0.0"}}',
        }])

        self.assertEqual(result["project_type"], "Unknown")
        self.assertEqual(result["frameworks"], [])

    def test_manifest_project_name_is_framework_evidence(self):
        result = detect_architecture([{
            "path": "packages/react/package.json",
            "content": '{"name":"react","dependencies":{"loose-envify":"^1"}}',
        }])

        self.assertEqual(result["project_type"], "Frontend")
        self.assertEqual(result["dependency_count"], 1)
        self.assertEqual(result["frameworks"][0]["name"], "React")
        self.assertIn("project name: react", result["frameworks"][0]["evidence"][0])

    def test_missing_and_malformed_manifests_are_reported_without_crashing(self):
        missing = detect_architecture([])
        malformed = detect_architecture([{
            "path": "package.json",
            "content": "{ invalid json",
        }])
        wrong_shape = detect_architecture([{
            "path": "package.json",
            "content": "[]",
        }])

        self.assertEqual(missing["project_type"], "Unknown")
        self.assertEqual(missing["manifest_errors"], [])
        self.assertEqual(malformed["project_type"], "Unknown")
        self.assertEqual(malformed["manifest_errors"][0]["path"], "package.json")
        self.assertEqual(wrong_shape["project_type"], "Unknown")
        self.assertTrue(wrong_shape["manifest_errors"])

    def test_supported_non_npm_manifests_extract_frameworks(self):
        files = [
            {
                "path": "go.mod",
                "content": "module example.com/app\nrequire github.com/gin-gonic/gin v1.10.0\n",
            },
            {
                "path": "pom.xml",
                "content": (
                    "<project><dependencies><dependency>"
                    "<groupId>org.springframework.boot</groupId>"
                    "<artifactId>spring-boot-starter-web</artifactId>"
                    "<version>3.3.0</version>"
                    "</dependency></dependencies></project>"
                ),
            },
        ]

        result = detect_architecture(files)

        self.assertEqual(result["project_type"], "Backend")
        self.assertEqual(
            {framework["name"] for framework in result["frameworks"]},
            {"Gin", "Spring Boot"},
        )


class RepositoryPipelineTests(unittest.TestCase):
    def test_source_files_rank_above_fixtures_scripts_and_tool_configs(self):
        source = {"path": "packages/ui/src/components/Button.tsx"}
        candidates = [
            {"path": "packages/compiler/fixtures/example.js"},
            {"path": "scripts/build.js"},
            {"path": "vite.config.js"},
        ]

        self.assertLess(file_priority(source), file_priority(candidates[0]))
        self.assertLess(file_priority(source), file_priority(candidates[1]))
        self.assertLess(file_priority(source), file_priority(candidates[2]))
        self.assertLess(
            file_priority(source),
            file_priority({"path": "packages/ui/index.js"}),
        )
        self.assertLess(
            file_priority({"path": "package.json"}),
            file_priority(source),
        )

        architecture = detect_architecture([
            {"path": "packages/ui/index.js", "content": ""},
        ])
        self.assertEqual(architecture["entry_points"], [])

    def test_project_named_package_sources_get_generic_mono_repo_priority(self):
        project_package = {"path": "packages/acme-ui/src/components/Button.tsx"}
        sibling_package = {"path": "packages/other/src/index.ts"}

        self.assertLess(
            file_priority(project_package, "acme-ui"),
            file_priority(sibling_package, "acme-ui"),
        )

    def test_tree_filter_keeps_nested_manifests_and_supported_components(self):
        tree_entries = [
            {"path": "web/package.json", "type": "blob", "sha": "a", "size": 20},
            {"path": "api/requirements-dev.txt", "type": "blob", "sha": "b", "size": 20},
            {"path": "docs/README.md", "type": "blob", "sha": "c", "size": 20},
            {"path": "src/App.vue", "type": "blob", "sha": "d", "size": 20},
            {"path": "node_modules/pkg/index.js", "type": "blob", "sha": "e", "size": 20},
        ]
        response = Mock()
        response.json.return_value = {"tree": tree_entries, "truncated": False}

        with patch("github_service.github_client.get", return_value=response):
            tree = get_repository_tree("owner", "repo", "main")

        paths = {file["path"] for file in tree["filtered_files"]}
        self.assertTrue({"web/package.json", "api/requirements-dev.txt"} <= paths)
        self.assertIn("src/App.vue", paths)
        self.assertIn("docs/README.md", paths)
        self.assertNotIn("node_modules/pkg/index.js", paths)

    def test_oversized_files_do_not_consume_the_retrieval_limit(self):
        files = [
            {"path": "src/00-large.py", "size": 200_000},
            *[
                {"path": f"src/module_{index:02}.py", "size": 100}
                for index in range(25)
            ],
        ]

        with patch(
            "github_service.get_file_content",
            side_effect=lambda owner, repo, path: {
                "path": path,
                "content": "pass",
                "size": 100,
            },
        ) as get_content:
            retrieved = get_multiple_file_contents("owner", "repo", files)

        self.assertEqual(len(retrieved), 20)
        self.assertEqual(get_content.call_count, 20)
        self.assertNotIn("src/00-large.py", {file["path"] for file in retrieved})

    def test_workspace_manifests_are_reserved_without_crowding_source(self):
        files = [
            {"path": "package.json", "size": 20},
            *[
                {"path": f"packages/pkg_{index}/package.json", "size": 20}
                for index in range(10)
            ],
            *[
                {"path": f"packages/pkg_{index}/src/index.js", "size": 20}
                for index in range(25)
            ],
        ]

        with patch(
            "github_service.get_file_content",
            side_effect=lambda owner, repo, path: {
                "path": path,
                "content": "",
                "size": 20,
            },
        ):
            retrieved = get_multiple_file_contents("owner", "repo", files)

        paths = {file["path"] for file in retrieved}
        self.assertIn("package.json", paths)
        self.assertEqual(sum(path.endswith("package.json") for path in paths), 6)
        self.assertEqual(len(retrieved), 20)
        self.assertGreaterEqual(
            sum("/src/" in path for path in paths),
            14,
        )

    def test_structure_analysis_skips_manifests_and_test_fixtures(self):
        files = [
            {
                "path": "package.json",
                "content": '{"dependencies":{"react":"^19"}}',
            },
            {"path": "src/main.py", "content": "def run():\n    return True\n"},
            {"path": "tests/test_helper.py", "content": "def ignored():\n    pass\n"},
        ]

        structure = analyze_repository_structure(files)
        summary = analyze_repository_files(files)

        self.assertEqual(structure["total_files_analyzed"], 1)
        self.assertEqual(structure["total_functions"], 1)
        self.assertEqual(summary["total_files_analyzed"], 1)
        self.assertEqual(summary["dependencies"], ["react"])
        self.assertEqual(analyze_source_file("README.md", "docs")["language"], "Unsupported")

    def test_hermes_extracts_named_object_methods_without_duplicates(self):
        result = analyze_source_file(
            "src/user.js",
            "const user = { getName(id) { return id; }, run: (value) => value };",
        )

        functions = result["functions"]
        self.assertEqual(
            [(function["name"], function["parameters"]) for function in functions],
            [("getName", ["id"]), ("run", ["value"])],
        )

    def test_parser_preserves_partial_and_failed_statuses(self):
        python_result = analyze_source_file("src/broken.py", "def broken(:\n")
        javascript_result = analyze_source_file("src/broken.js", "const = ;")

        self.assertEqual(python_result["parse_status"], "partial")
        self.assertTrue(python_result["parse_errors"])
        self.assertEqual(javascript_result["parse_status"], "failed")
        self.assertTrue(javascript_result["parse_errors"])

    def test_complete_api_pipeline_with_controlled_repository_data(self):
        import main

        repository = {
            "name": "demo",
            "full_name": "acme/demo",
            "description": "controlled test repository",
            "language": "TypeScript",
            "stars": 1,
            "default_branch": "main",
            "url": "https://github.com/acme/demo",
        }
        tree = {
            "total_entries": 3,
            "filtered_count": 3,
            "filtered_files": [],
            "truncated": False,
        }
        retrieved = [
            {
                "path": "package.json",
                "content": '{"dependencies":{"react":"^19","express":"^5"}}',
                "size": 45,
            },
            {
                "path": "src/App.tsx",
                "content": "export const App = () => <main />;",
                "size": 35,
            },
            {
                "path": "server/main.py",
                "content": "def create_app():\n    return None\n",
                "size": 35,
            },
        ]

        with (
            patch("main.get_repository_info", return_value=repository),
            patch("main.get_repository_tree", return_value=tree),
            patch("main.get_multiple_file_contents", return_value=retrieved) as fetch,
        ):
            response = main.analyze_repository(
                main.RepositoryRequest(repo_url="https://github.com/acme/demo")
            )

        self.assertEqual(response["repository"]["full_name"], "acme/demo")
        self.assertEqual(response["architecture"]["project_type"], "Full-stack")
        self.assertEqual(response["file_analysis"]["retrieved_files"], 3)
        self.assertEqual(response["file_analysis"]["source_files_analyzed"], 2)
        self.assertEqual(response["code_structure"]["total_files_analyzed"], 2)
        self.assertEqual(fetch.call_args.kwargs["max_files"], 20)


if __name__ == "__main__":
    unittest.main()
