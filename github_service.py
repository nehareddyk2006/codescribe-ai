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

import base64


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

        if filename in configuration_files:
            category = 0
        elif filename in entrypoint_files:
            category = 1
        elif filename in IMPORTANT_FILENAMES:
            category = 3
        elif any(
            filename.endswith(ext)
            for ext in ALLOWED_EXTENSIONS
        ):
            category = 2
        else:
            category = 4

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
