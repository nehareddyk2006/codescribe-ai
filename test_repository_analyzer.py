
from github_service import (
    get_repository_info,
    get_repository_tree,
    get_multiple_file_contents
)

from repository_analyzer import analyze_repository_structure


# 1. Fetch repository information
owner = "facebook"
repo = "react"

repository = get_repository_info(owner, repo)

# Handle GitHub repository redirects
canonical_owner, canonical_repo = repository["full_name"].split("/")

branch = repository["default_branch"]


# 2. Retrieve repository file tree
tree = get_repository_tree(
    canonical_owner,
    canonical_repo,
    branch
)


# 3. Retrieve actual source file contents
files = get_multiple_file_contents(
    canonical_owner,
    canonical_repo,
    tree["filtered_files"],
    max_files=20
)


# 4. Analyze repository structure
analysis = analyze_repository_structure(files)


# 5. Display results
print("\nREPOSITORY STRUCTURE ANALYSIS")
print("=" * 45)

print("Repository:", repository["full_name"])
print("Files analyzed:", analysis["total_files_analyzed"])
print("Total classes:", analysis["total_classes"])
print("Total functions:", analysis["total_functions"])
print("Total interfaces:", analysis["total_interfaces"])

print("\nFILE-BY-FILE ANALYSIS")
print("=" * 45)

for file in analysis["files"]:

    print("\nFile:", file["path"])
    print("Language:", file["language"])

    print("Classes:", [
        item["name"] for item in file["classes"]
    ])

    print("Functions:", [
        item["name"] for item in file["functions"]
    ])

    print("Interfaces:", [
        item["name"] for item in file["interfaces"]
    ])

    print("Imports:", file["imports"][:5])
