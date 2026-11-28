
from fastapi import FastAPI
from pydantic import BaseModel, HttpUrl

# Create our FastAPI application
app = FastAPI(
    title="CodeScribe AI",
    description="An AI-powered codebase documentation assistant",
    version="1.0.0"
)


# Define the structure of incoming repository requests
class RepositoryRequest(BaseModel):
    repo_url: HttpUrl


# First endpoint: Check whether our backend is running
@app.get("/")
def home():
    return {
        "message": "Welcome to CodeScribe AI!",
        "status": "Backend is running"
    }


# Second endpoint: Health check
@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# Third endpoint: Accept a GitHub repository URL
@app.post("/analyze")
def analyze_repository(request: RepositoryRequest):
    return {
        "message": "Repository URL received successfully!",
        "repo_url": str(request.repo_url)
    }
