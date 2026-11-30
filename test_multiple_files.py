
from github_service import (
    get_repository_tree,
    get_multiple_file_contents
)

owner = "react"
repo = "react"

# Step 1: Get filtered repository files
tree = get_repository_tree(owner, repo)

# Step 2: Download selected files
files = get_multiple_file_contents(
    owner,
    repo,
    tree["filtered_files"],
    max_files=20
)

# Step 3: Display results
print("Files successfully retrieved:", len(files))

for file in files:
    print("\nFile:", file["path"])
    print("Size:", file["size"], "bytes")
    print("Content preview:")
    print(file["content"][:200])
