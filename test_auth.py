
from github_service import github_client

response = github_client.get(
    "https://api.github.com/rate_limit"
)

response.raise_for_status()

data = response.json()

print("Authenticated GitHub API connection!")
print("Core API limit:", data["resources"]["core"]["limit"])
print("Remaining requests:", data["resources"]["core"]["remaining"])
