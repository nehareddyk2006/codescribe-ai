
import httpx

url = "https://api.github.com/repos/react/react/git/trees/main?recursive=1"

response = httpx.get(
    url,
    follow_redirects=True,
    timeout=30.0
)

response.raise_for_status()

data = response.json()

print("Total entries:", len(data["tree"]))
print("Tree truncated:", data["truncated"])

for item in data["tree"][:20]:
    print(item["path"], "-", item["type"])
