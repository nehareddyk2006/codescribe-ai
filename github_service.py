import base64
import httpx
import os
import re
from dotenv import load_dotenv
# Load environment variables from .env
load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

if not GITHUB_TOKEN:
    raise ValueError("GITHUB_TOKEN is missing from .env")
# Reusable authenticated GitHub API client
github_client = httpx.Client(
    headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28"
    },
    follow_redirects=True,
    timeout=30.0
)
# --------------------------------------------------
# FILE FILTERING CONFIGURATION
# --------------------------------------------------

ALLOWED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".html", ".css", ".scss",
    ".java", ".go", ".rs", ".c", ".cpp",
    ".h", ".cs", ".php", ".rb", ".sh", ".vue", ".svelte",
    ".sql"
}

CODE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".java", ".go", ".rs", ".c", ".cpp",
    ".h", ".cs", ".php", ".rb", ".mjs", ".cjs",
    ".html", ".css", ".scss", ".vue", ".svelte"
}

IGNORED_DIRECTORIES = {
    ".git",
    ".claude",
    ".github",
    ".codesandbox",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    "coverage",
    ".next",
    ".cache",
    ".turbo",
    "target",
    "vendor",
    "third_party",
    "third-party",
    "out"
}

IMPORTANT_FILENAMES = {
    "README.md",
    "CONTRIBUTING.md",
    "ARCHITECTURE.md",
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Pipfile",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "Dockerfile",
    "docker-compose.yml",
    "Makefile",
    "tsconfig.json",
    "setup.py",
    "setup.cfg",
    "composer.json",
    "Gemfile",
    "mix.exs",
    "pubspec.yaml",
    "build.gradle.kts",
    "settings.gradle",
    "settings.gradle.kts",
    "Package.swift"
}

MANIFEST_FILENAMES = {
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Pipfile",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "composer.json",
    "Gemfile",
    "mix.exs",
    "pubspec.yaml",
    "setup.py",
    "setup.cfg",
    "Package.swift",
    "Directory.Build.props",
    "Directory.Packages.props"
}
MANIFEST_FILENAMES_LOWER = {name.lower() for name in MANIFEST_FILENAMES}

CONFIG_FILE_PREFIXES = (
    ".eslintrc",
    ".prettierrc",
    ".babelrc",
    "babel.config",
    "webpack.config",
    "vite.config",
    "jest.config",
    "rollup.config"
)

TEST_DIRECTORIES = {
    "test", "tests", "__tests__",
    "fixture", "fixtures",
    "example", "examples",
    "benchmark", "benchmarks"
}

PREFERRED_SOURCE_DIRECTORIES = {
    "src", "app", "pages", "components", "routes",
    "api", "lib", "backend", "server", "cmd", "internal"
}

ENTRYPOINT_FILENAMES = {
    "main.py", "app.py", "manage.py", "wsgi.py", "asgi.py",
    "main.go", "main.rs", "program.cs",
    "index.js", "index.jsx", "index.ts", "index.tsx",
    "main.js", "main.jsx", "main.ts", "main.tsx",
    "server.js", "server.jsx", "server.ts", "server.tsx",
    "application.java", "main.java", "index.php", "config.ru"
}


def is_manifest_file(path: str) -> bool:
    """Return whether a path names a supported dependency/project manifest."""
    filename = path.replace("\\", "/").rsplit("/", 1)[-1]
    lowered = filename.lower()
    return (
        lowered in MANIFEST_FILENAMES_LOWER
        or (
            lowered.startswith("requirements")
            and lowered.endswith((".txt", ".in"))
        )
        or lowered.endswith((".csproj", ".fsproj", ".vbproj"))
    )


def _is_test_path(path_parts, filename):
    lowered_filename = filename.lower()
    return (
        any(part.lower() in TEST_DIRECTORIES for part in path_parts)
        or any("testing" in part.lower() for part in path_parts)
        or ".test." in lowered_filename
        or ".spec." in lowered_filename
        or lowered_filename.startswith("test_")
        or lowered_filename.endswith((".snap", ".snapshot"))
    )


def _is_generated_path(path_parts, filename):
    generated_directories = {
        "generated", "__generated__", "gen", "fixtures",
        "__fixtures__", "snapshots", "__snapshots__"
    }
    lowered_filename = filename.lower()
    return (
        any(part.lower() in generated_directories for part in path_parts)
        or ".generated." in lowered_filename
        or lowered_filename.endswith((".min.js", ".min.css"))
    )


def _normalize_project_slug(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def file_priority(file, project_name=None):
    """Sort manifests and useful implementation files ahead of noise."""
    path = file["path"].replace("\\", "/")
    path_parts = path.split("/")
    filename = path_parts[-1]
    lowered_parts = [part.lower() for part in path_parts]
    lowered_filename = filename.lower()
    extension = "." + lowered_filename.rsplit(".", 1)[-1] if "." in lowered_filename else ""
    project_slug = _normalize_project_slug(project_name) if project_name else ""
    package_slug = (
        _normalize_project_slug(lowered_parts[1])
        if len(lowered_parts) > 1 and lowered_parts[0] == "packages"
        else ""
    )
    is_exact_project_package = (
        bool(project_slug)
        and len(lowered_parts) > 1
        and lowered_parts[0] == "packages"
        and package_slug == project_slug
    )
    is_related_project_package = (
        bool(project_slug)
        and len(lowered_parts) > 1
        and lowered_parts[0] == "packages"
        and package_slug.startswith(project_slug + "-")
    )

    is_manifest = is_manifest_file(path)
    is_tooling_config = filename.startswith(CONFIG_FILE_PREFIXES)
    is_config = (
        is_tooling_config
        or lowered_filename in {
            "dockerfile", "docker-compose.yml", "tsconfig.json",
            "makefile", "readme.md", "contributing.md", "architecture.md"
        }
        or (filename in IMPORTANT_FILENAMES and not is_manifest)
    )
    is_test = _is_test_path(lowered_parts, filename)
    is_generated = _is_generated_path(lowered_parts, filename)
    is_script = "scripts" in lowered_parts or lowered_filename.endswith((".sh", ".bat", ".ps1"))
    is_type_definition = (
        "flow-typed" in lowered_parts
        or lowered_filename.endswith(".d.ts")
    )
    is_source = extension in CODE_EXTENSIONS
    has_preferred_directory = any(
        part in PREFERRED_SOURCE_DIRECTORIES for part in lowered_parts
    )
    is_root_entrypoint = (
        len(path_parts) == 1 and lowered_filename in ENTRYPOINT_FILENAMES
    )
    is_project_package_source = (
        len(lowered_parts) > 2
        and (is_exact_project_package or is_related_project_package)
        and any(part in {"src", "lib"} for part in lowered_parts[2:])
    )

    if is_manifest and not is_test and not is_generated:
        category = 0 if len(path_parts) == 1 else 8
    elif (
        is_source
        and not is_test
        and not is_generated
        and not is_config
        and not is_type_definition
        and not is_script
    ):
        if is_project_package_source and is_exact_project_package:
            category = 1
        elif is_project_package_source:
            category = 2
        elif has_preferred_directory or is_root_entrypoint:
            category = 3
        else:
            category = 4
    elif is_config:
        category = 5
    elif is_script:
        category = 6
    elif is_test or is_generated or is_type_definition:
        category = 7
    elif filename in IMPORTANT_FILENAMES:
        category = 8
    else:
        category = 9

    return (category, path.count("/"), path)

# --------------------------------------------------
# 1. FETCH REPOSITORY METADATA
# --------------------------------------------------

def get_repository_info(owner: str, repo: str):

    url = f"https://api.github.com/repos/{owner}/{repo}"

    response = github_client.get(url)

    response.raise_for_status()

    data = response.json()

    return {
        "name": data["name"],
        "full_name": data["full_name"],
        "description": data["description"],
        "language": data["language"],
        "stars": data["stargazers_count"],
        "default_branch": data["default_branch"],
        "url": data["html_url"]
    }


# --------------------------------------------------
# 2. FETCH AND FILTER REPOSITORY FILE TREE
# --------------------------------------------------

def get_repository_tree(owner: str, repo: str, branch: str = "main"):

    url = (
        f"https://api.github.com/repos/{owner}/{repo}"
        f"/git/trees/{branch}?recursive=1"
    )

    response = github_client.get(url)

    response.raise_for_status()

    data = response.json()

    filtered_files = []

    for item in data["tree"]:

        if item["type"] != "blob":
            continue

        path = item["path"]
        filename = path.split("/")[-1]
        folders = [folder.lower() for folder in path.split("/")[:-1]]

        # Ignore unnecessary directories
        if any(folder in IGNORED_DIRECTORIES for folder in folders):
            continue

        # Keep manifests even when they do not have a source-code extension.
        if is_manifest_file(path) or filename in IMPORTANT_FILENAMES:
            filtered_files.append({
                "path": path,
                "sha": item["sha"],
                "size": item.get("size", 0)
            })
            continue

        # Keep useful source-code extensions
        extension = "." + filename.split(".")[-1] if "." in filename else ""

        if extension in ALLOWED_EXTENSIONS:
            filtered_files.append({
                "path": path,
                "sha": item["sha"],
                "size": item.get("size", 0)
            })

    return {
        "total_entries": len(data["tree"]),
        "filtered_files": filtered_files,
        "filtered_count": len(filtered_files),
        "truncated": data["truncated"]
    }
def get_file_content(owner: str, repo: str, path: str):

    url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"

    response = github_client.get(url)

    response.raise_for_status()

    data = response.json()

    if data["type"] != "file":
        raise ValueError("The requested path is not a file")

    # GitHub returns file content encoded in Base64
    content = base64.b64decode(data["content"]).decode(
        "utf-8",
        errors="replace"

    )

    return {
        "path": data["path"],
        "content": content,
        "size": data["size"]
    }



def get_multiple_file_contents(
    owner: str,
    repo: str,
    files: list,
    max_files: int = 20,
    max_file_size: int = 100_000
):
    retrieved_files = []
    retrieval_limit = min(max(max_files, 0), 20)
    sorted_files = sorted(files, key=lambda file: file_priority(file, repo))
    root_manifests = [
        file for file in sorted_files
        if is_manifest_file(file["path"]) and "/" not in file["path"]
    ]
    nested_manifests = [
        file for file in sorted_files
        if (
            is_manifest_file(file["path"])
            and "/" in file["path"]
            and not _is_test_path(
                file["path"].lower().split("/")[:-1],
                file["path"].rsplit("/", 1)[-1],
            )
            and not _is_generated_path(
                file["path"].lower().split("/")[:-1],
                file["path"].rsplit("/", 1)[-1],
            )
        )
    ]
    project_slug = _normalize_project_slug(repo)

    def nested_manifest_priority(file):
        parts = file["path"].lower().split("/")
        package_slug = (
            _normalize_project_slug(parts[1])
            if len(parts) > 1 and parts[0] == "packages"
            else ""
        )
        if package_slug == project_slug:
            rank = 0
        elif package_slug.startswith(project_slug + "-") and project_slug:
            rank = 1
        elif any(part in PREFERRED_SOURCE_DIRECTORIES for part in parts[:-1]):
            rank = 2
        else:
            rank = 3
        return (rank, file["path"].count("/"), file["path"])

    nested_manifests.sort(key=nested_manifest_priority)

    # Reserve a small portion of the 20-file budget for workspace manifests,
    # without letting monorepo package manifests crowd out implementation code.
    manifest_slots = min(6, retrieval_limit)
    selected_manifests = root_manifests[:retrieval_limit]
    nested_slots = max(0, manifest_slots - len(selected_manifests))
    selected_manifests.extend(nested_manifests[:nested_slots])
    selected_paths = {file["path"] for file in selected_manifests}
    ordered_files = selected_manifests + [
        file for file in sorted_files if file["path"] not in selected_paths
    ]

    # Continue past oversized files so they do not reduce the useful file count.
    for file in ordered_files:
        if len(retrieved_files) >= retrieval_limit:
            break
        if file["size"] > max_file_size:
            continue

        try:
            result = get_file_content(
                owner,
                repo,
                file["path"]
            )

            retrieved_files.append(result)

        except (httpx.HTTPError, ValueError) as error:
            print(f"Could not retrieve {file['path']}: {error}")

    return retrieved_files

def get_branch_head_commit(owner: str, repo: str, branch: str):
    """Get the latest commit on a repository branch."""

    url = (
        f"https://api.github.com/repos/{owner}/{repo}"
        f"/commits/{branch}"
    )

    response = github_client.get(url)
    response.raise_for_status()

    data = response.json()

    return {
        "sha": data["sha"],
        "message": data["commit"]["message"],
        "url": data["html_url"],
        "date": data["commit"]["committer"]["date"]
    }


def compare_repository_commits(
    owner: str,
    repo: str,
    base_sha: str,
    head_sha: str
):
    """Compare two commits using GitHub's compare API."""

    url = (
        f"https://api.github.com/repos/{owner}/{repo}"
        f"/compare/{base_sha}...{head_sha}"
    )

    response = github_client.get(
        url,
        params={"per_page": 100}
    )
    response.raise_for_status()

    data = response.json()

    changed_files = []

    for file in data.get("files", []):
        changed_files.append({
            "filename": file["filename"],
            "status": file["status"],
            "additions": file["additions"],
            "deletions": file["deletions"],
            "changes": file["changes"],
            "patch": file.get("patch", "")[:4000]
        })

    commits = [
        {
            "sha": commit["sha"],
            "message": commit["commit"]["message"],
            "url": commit["html_url"]
        }
        for commit in data.get("commits", [])
    ]

    return {
        "status": data["status"],
        "ahead_by": data["ahead_by"],
        "behind_by": data["behind_by"],
        "total_commits": data["total_commits"],
        "commits": commits,
        "files": changed_files
    }
