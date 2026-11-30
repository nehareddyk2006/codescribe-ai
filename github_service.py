import base64
import httpx
import os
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
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".scss",
    ".java", ".go", ".rs", ".c", ".cpp",
    ".h", ".cs", ".php", ".rb", ".sh",
    ".sql"
}

CODE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".java", ".go", ".rs", ".c", ".cpp",
    ".h", ".cs", ".php", ".rb"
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
    ".next"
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
    "tsconfig.json"
}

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
CORE_PACKAGES = {
    "react",
    "react-dom",
    "react-reconciler",
    "scheduler",
    "shared"
}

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
        folders = path.split("/")[:-1]

        # Ignore unnecessary directories
        if any(folder in IGNORED_DIRECTORIES for folder in folders):
            continue

        # Keep important project files
        if filename in IMPORTANT_FILENAMES:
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
    max_files: int = 100,
    max_file_size: int = 100_000
):
    retrieved_files = []

    configuration_files = {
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
        "tsconfig.json",
    }

    entrypoint_files = {
        "main.py",
        "app.py",
        "index.js",
        "index.ts",
        "server.js",
        "server.ts",
    }

    
    def file_priority(file):
        path = file["path"]
        filename = path.split("/")[-1]
        path_parts = path.lower().split("/")
        extension = "." + filename.split(".")[-1] if "." in filename else ""

        is_root_file = len(path_parts) == 1

        # Detect project and tooling configuration files separately
        is_tooling_config = filename.startswith(CONFIG_FILE_PREFIXES)
        is_config = filename in configuration_files and not is_tooling_config

        # Detect tests and fixtures
        is_test = (
            any(part in TEST_DIRECTORIES for part in path_parts)
            or any("testing" in part for part in path_parts)
            or ".test." in filename.lower()
            or ".spec." in filename.lower()
            or filename.lower().startswith("test_")
        )

        # Detect scripts
        is_script = "scripts" in path_parts
        is_core_package = (
            len(path_parts) > 2
            and path_parts[0] == "packages"
            and path_parts[1] in CORE_PACKAGES
        )
        is_core_implementation = (
            is_core_package
            and any(part in {"src", "lib"} for part in path_parts)
        )
        is_type_definition = (
            "flow-typed" in path_parts
            or filename.endswith(".d.ts")
        )

        if is_root_file and is_config:
            category = 0
        elif is_root_file and filename in entrypoint_files:
            category = 1
        elif (
            is_core_implementation
            and extension in CODE_EXTENSIONS
            and not is_test
            and not is_config
        ):
            category = 2
        elif (
            is_core_package
            and extension in CODE_EXTENSIONS
            and not is_test
            and not is_config
        ):
            category = 3
        elif (
            extension in CODE_EXTENSIONS
            and not is_test
            and not is_config
            and not is_script
            and not is_type_definition
        ):
            category = 4
        elif filename in entrypoint_files and not is_test:
            category = 5
        elif is_config or is_tooling_config:
            category = 6
        elif filename in IMPORTANT_FILENAMES:
            category = 7
        elif is_script:
            category = 8
        elif is_test or is_type_definition:
            category = 9
        else:
            category = 10

        return (category, path.count("/"), path)

    # Sort files according to priority
    sorted_files = sorted(files, key=file_priority)

    # Retrieve files within our limits
    for file in sorted_files[:max_files]:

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
