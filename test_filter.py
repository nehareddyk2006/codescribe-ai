
from github_service import get_repository_tree

result = get_repository_tree("react", "react", "main")

print("Total GitHub entries:", result["total_entries"])
print("Useful files:", result["filtered_count"])
print("Tree truncated:", result["truncated"])

print("\nFirst 30 useful files:")

for file in result["filtered_files"][:30]:
    print(file["path"])
