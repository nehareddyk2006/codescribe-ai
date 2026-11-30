from architecture_detector import detect_architecture, get_manifest_data


test_files = [
    {
        "path": "package.json",
        "content": """
        {
            "dependencies": {
                "react": "^19.0.0",
                "next": "^15.0.0",
                "express": "^5.0.0"
            }
        }
        """
    },
    {"path": "src/app/page.tsx", "content": ""},
    {"path": "server.js", "content": ""},
    {"path": "src/components/Header.jsx", "content": ""},
]

result = detect_architecture(test_files)

print("ARCHITECTURE ANALYSIS")
print("=====================")
print(result)

manifest_test_files = [
    {
        "path": "package.json",
        "content": '{"dependencies": {"react": "^19.0.0", "next": "^15.0.0"}}'
    }
]

dependencies = get_manifest_data(manifest_test_files)
print("React detected:", "react" in dependencies)
print("Next.js detected:", "next" in dependencies)
print("Dependencies:", sorted(dependencies))
