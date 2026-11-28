
from fastapi import FastAPI
from pydantic import BaseModel, HttpUrl, field_validator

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
        # Check that the domain is GitHub
        if url.host != "github.com":
            raise ValueError("Only GitHub repository URLs are accepted")

        # Extract username and repository name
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
    return {
        "status": "healthy"
    }


@app.post("/analyze")
def analyze_repository(request: RepositoryRequest):
    return {
        "message": "Repository URL received successfully!",
        "repo_url": str(request.repo_url)
    }
