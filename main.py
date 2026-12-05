
import httpx
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field, HttpUrl, field_validator

from code_analyzer import analyze_repository_files
from repository_analyzer import analyze_repository_structure
from architecture_detector import detect_architecture

from ai_analyzer import (
    generate_repository_documentation,
    analyze_repository_changes
)

from analysis_store import save_analysis, get_analysis
from qa_service import answer_repository_question

from github_service import (
    get_repository_info,
    get_repository_tree,
    get_multiple_file_contents,
    get_branch_head_commit,
    compare_repository_commits
)

from repository_history import (
    initialize_history_db,
    get_repository_snapshot,
    save_repository_snapshot,
    save_pending_documentation,
    get_pending_documentation,
    accept_pending_documentation,
    reject_pending_documentation
)

from report_generator import create_report


app = FastAPI(
    title="CodeScribe AI",
    description="An AI-powered codebase documentation assistant",
    version="1.0.0"
)

# Ensure the persistent repository history tables exist.
initialize_history_db()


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


class AskRequest(BaseModel):
    analysis_id: str
    question: str = Field(min_length=3, max_length=1000)


class RepositoryActionRequest(BaseModel):
    repository: str = Field(min_length=3, max_length=200)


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

    parts = request.repo_url.path.strip("/").split("/")
    owner = parts[0]
    repo = parts[1].removesuffix(".git")

    try:
        # 1. Fetch repository metadata.
        repository_data = get_repository_info(owner, repo)

        canonical_owner, canonical_repo = (
            repository_data["full_name"].split("/", 1)
        )

        repository_name = repository_data["full_name"]
        default_branch = repository_data["default_branch"]

        # 2. Get the current branch HEAD commit.
        latest_commit = get_branch_head_commit(
            canonical_owner,
            canonical_repo,
            default_branch
        )

        current_sha = latest_commit["sha"]

        # 3. Retrieve the repository's selected source files.
        tree_data = get_repository_tree(
            canonical_owner,
            canonical_repo,
            default_branch
        )

        retrieved_files = get_multiple_file_contents(
            canonical_owner,
            canonical_repo,
            tree_data["filtered_files"],
            max_files=20
        )

        # 4. Analyze the repository.
        file_analysis = analyze_repository_files(retrieved_files)
        code_structure = analyze_repository_structure(retrieved_files)
        architecture = detect_architecture(retrieved_files)

        # 5. Load the last accepted documentation snapshot.
        previous_snapshot = get_repository_snapshot(repository_name)

        change_detection = {
            "is_first_analysis": previous_snapshot is None,
            "changes_detected": False,
            "status": "first_analysis",
            "previous_commit": None,
            "current_commit": current_sha,
            "changed_files": [],
            "total_commits": 0
        }

        documentation = None
        proposed_documentation = None
        change_report = None

        # FIRST ANALYSIS
        if previous_snapshot is None:

            documentation = generate_repository_documentation(
                repository_data,
                retrieved_files
            )

            # Establish the first accepted baseline.
            save_repository_snapshot(
                repository_name,
                default_branch,
                current_sha,
                documentation
            )

        # DEFAULT BRANCH CHANGED
        elif previous_snapshot["branch"] != default_branch:

            proposed_documentation = (
                generate_repository_documentation(
                    repository_data,
                    retrieved_files
                )
            )

            change_report = (
                "# Repository Change Impact\n\n"
                "## Change Summary\n"
                f"The repository's default branch changed from "
                f"`{previous_snapshot['branch']}` to `{default_branch}`.\n\n"
                "## Impact Level\n"
                "Medium — the previous and current branches may contain "
                "different code histories.\n\n"
                "## Review Notes\n"
                "The branches were not compared because they may represent "
                "different histories. Review the proposed documentation "
                "before accepting it as the new baseline."
            )

            save_pending_documentation(
                repository_name,
                default_branch,
                current_sha,
                proposed_documentation,
                change_report
            )

            documentation = previous_snapshot["documentation"]

            change_detection.update({
                "changes_detected": True,
                "status": "branch_changed",
                "previous_commit": previous_snapshot["commit_sha"]
            })

        # SAME BRANCH: CHECK FOR NEW COMMITS
        else:

            previous_sha = previous_snapshot["commit_sha"]

            change_detection["previous_commit"] = previous_sha

            if current_sha == previous_sha:

                # No new commits. Reuse the accepted README.
                documentation = previous_snapshot["documentation"]
                change_detection["status"] = "unchanged"

            else:

                # Compare the previous accepted commit with current HEAD.
                comparison = compare_repository_commits(
                    canonical_owner,
                    canonical_repo,
                    previous_sha,
                    current_sha
                )

                change_detection.update({
                    "changes_detected": True,
                    "status": comparison["status"],
                    "total_commits": comparison["total_commits"],
                    "changed_files": comparison["files"],
                    "ahead_by": comparison["ahead_by"],
                    "behind_by": comparison["behind_by"]
                })

                # Generate the proposed current README.
                proposed_documentation = (
                    generate_repository_documentation(
                        repository_data,
                        retrieved_files
                    )
                )

                # Ask Gemini to evaluate documentation impact.
                change_report = analyze_repository_changes(
                    repository_data,
                    previous_snapshot["documentation"],
                    proposed_documentation,
                    comparison
                )

                # Save as pending. Do not overwrite the accepted snapshot.
                save_pending_documentation(
                    repository_name,
                    default_branch,
                    current_sha,
                    proposed_documentation,
                    change_report
                )

                documentation = previous_snapshot["documentation"]

        # 6. Store analysis context for repository Q&A.
        analysis_id = uuid4().hex

        save_analysis(
            analysis_id,
            {
                "repository": repository_data,
                "files": retrieved_files,
                "documentation": documentation
            }
        )

        # 7. Return the analysis and documentation-change information.
        return {
            "message": "Repository analyzed successfully!",
            "analysis_id": analysis_id,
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
            "documentation": documentation,
            "code_structure": code_structure,

            "change_detection": change_detection,
            "proposed_documentation": proposed_documentation,
            "change_report": change_report
        }

    except httpx.HTTPStatusError as error:

        if error.response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail="GitHub repository or commit not found"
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

    except RuntimeError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Repository analysis failed: {str(error)}"
        )


@app.get("/pending-update/{repository:path}")
def get_pending_update(repository: str):
    pending = get_pending_documentation(repository)

    if pending is None:
        raise HTTPException(
            status_code=404,
            detail="No pending documentation proposal found"
        )

    return {
        "message": "Pending documentation proposal found",
        "proposal": pending
    }


@app.post("/accept-update")
def accept_update(request: RepositoryActionRequest):

    accepted = accept_pending_documentation(request.repository)

    if not accepted:
        raise HTTPException(
            status_code=404,
            detail="No pending documentation proposal found"
        )

    return {
        "message": "Documentation proposal accepted successfully",
        "repository": request.repository
    }


@app.post("/reject-update")
def reject_update(request: RepositoryActionRequest):

    rejected = reject_pending_documentation(request.repository)

    if not rejected:
        raise HTTPException(
            status_code=404,
            detail="No pending documentation proposal found"
        )

    return {
        "message": "Documentation proposal rejected",
        "repository": request.repository
    }


@app.post("/ask")
def ask_repository(request: AskRequest):

    context = get_analysis(request.analysis_id)

    if context is None:
        raise HTTPException(
            status_code=404,
            detail="Analysis not found. Please analyze the repository again."
        )

    try:
        result = answer_repository_question(
            context,
            request.question
        )

        return {
            "message": "Question answered successfully!",
            "repository": context["repository"].get("full_name"),
            "question": request.question,
            "answer": result["answer"],
            "sources": result["sources"]
        }

    except RuntimeError:
        raise HTTPException(
            status_code=502,
            detail="AI question answering failed. Check the backend logs."
        )


@app.post("/generate-report")
def generate_repository_report(analysis: dict):

    try:
        pdf_bytes = create_report(analysis)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="README.pdf"'
            }
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {str(error)}"
        )
