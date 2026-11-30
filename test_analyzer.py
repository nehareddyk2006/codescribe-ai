from code_analyzer import analyze_repository_files
from github_service import (
    get_repository_tree,
    get_multiple_file_contents
)

owner = "react"
repo = "react"

tree = get_repository_tree(owner, repo)

files = get_multiple_file_contents(
    owner,
    repo,
    tree["filtered_files"],
    max_files=20
)

result = analyze_repository_files(files)

print("\nREPOSITORY ANALYSIS\n")
print("Files analyzed:", result["total_files_analyzed"])

print("\nLanguages:")
print(result["languages"])

print("\nDependencies:")
print(result["dependencies"])

print("\nSource files:")
for file in result["source_files"]:
    print(file)