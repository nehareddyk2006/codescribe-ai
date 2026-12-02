
import httpx
from code_analyzer import analyze_repository_files
from repository_analyzer import analyze_repository_structure
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, HttpUrl, field_validator
from architecture_detector import detect_architecture
from github_service import (
    get_repository_info,
    get_repository_tree,
    get_multiple_file_contents
)
from fastapi import Response
from report_generator import create_report
app = FastAPI(
    title="CodeScribe AI",
    description="An AI-powered codebase documentation assistant",
    version="1.0.0"
)


class RepositoryRequest(BaseModel):
    repo_url: HttpUrl

    @field_validator("repo_url")
    @classmethod
    def validate_github_repository(cls, url):
        if url.host != "github.com":
            raise ValueError("Only GitHub repository URLs are accepted")

        parts = url.path.strip("/").split("/")

        if len(parts) != 2 or not all(parts):
            raise ValueError(
                "URL must contain a GitHub username and repository name"
            )

        return url


@app.get("/")
def home():
    return {
        "message": "Welcome to CodeScribe AI!",
        "status": "Backend is running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}



@app.post("/analyze")
def analyze_repository(request: RepositoryRequest):

    # Extract owner and repository name from the URL
    parts = request.repo_url.path.strip("/").split("/")

    owner = parts[0]
    repo = parts[1].removesuffix(".git")

    try:
        # 1. Fetch repository metadata
        repository_data = get_repository_info(owner, repo)

        # Use GitHub's canonical repository name
        canonical_owner, canonical_repo = (
            repository_data["full_name"].split("/", 1)
        )

        # Get the actual default branch
        default_branch = repository_data["default_branch"]

        # 2. Retrieve and filter repository file tree
        tree_data = get_repository_tree(
            canonical_owner,
            canonical_repo,
            default_branch
        )

        # 3. Download selected file contents
        retrieved_files = get_multiple_file_contents(
            canonical_owner,
            canonical_repo,
            tree_data["filtered_files"],
            max_files=20
        )
        # 4. Analyze the retrieved source code
        file_analysis = analyze_repository_files(retrieved_files)
        code_structure = analyze_repository_structure(retrieved_files)
        architecture = detect_architecture(retrieved_files)

        # 5. Return repository analysis
        return {
            "message": "Repository analyzed successfully!",
            "repository": repository_data,
            "file_analysis": {
                "total_entries": tree_data["total_entries"],
                "filtered_files": tree_data["filtered_count"],
                "retrieved_files": len(retrieved_files),
                "tree_truncated": tree_data["truncated"],
                "source_files_analyzed": file_analysis["total_files_analyzed"],
                "languages": file_analysis["languages"],
                "dependencies": file_analysis["dependencies"],
                "source_files": file_analysis["source_files"],
                "files": [
                    {
                        "path": file["path"],
                        "size": file["size"]
                    }
                    for file in retrieved_files
                ]
            },
            "architecture": architecture,
            "code_structure": code_structure
        }

    except httpx.HTTPStatusError as error:

        if error.response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail="GitHub repository not found"
            )

        if error.response.status_code == 403:
            raise HTTPException(
                status_code=429,
                detail="GitHub API rate limit reached. Try again later."
            )

        raise HTTPException(
            status_code=502,
            detail="GitHub returned an unsuccessful response"
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to connect to GitHub. Try again later."
        )


@app.post("/generate-report")
def generate_repository_report(analysis: dict):
    try:
        pdf_bytes = create_report(analysis)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="codescribe-report.pdf"'
            }
        )
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {str(error)}"
        )
