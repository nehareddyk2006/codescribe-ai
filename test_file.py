
from github_service import get_file_content

result = get_file_content(
    "react",
    "react",
    "README.md"
)

print("File:", result["path"])
print("Size:", result["size"], "bytes")

print("\nFirst 1000 characters:\n")
print(result["content"][:1000])
