
from pathlib import Path
from architecture_detector import get_manifest_data


# --------------------------------------------------
# 1. PROGRAMMING LANGUAGE DETECTION
# --------------------------------------------------

LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript JSX",
    ".ts": "TypeScript",
    ".tsx": "TypeScript JSX",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".c": "C",
    ".cpp": "C++",
    ".cs": "C#",
    ".php": "PHP",
    ".rb": "Ruby",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
    ".sh": "Shell",
    ".vue": "Vue",
    ".svelte": "Svelte",
}

_NON_SOURCE_FILENAMES = {
    "setup.py",
    "setup.cfg",
    "dockerfile",
    "makefile",
    "conftest.py",
}
_TEST_PATH_PARTS = {
    "test", "tests", "__tests__", "fixture", "fixtures", "example",
    "examples", "benchmark", "benchmarks", "__fixtures__",
    "snapshot", "snapshots", "__snapshots__"
}
_GENERATED_PATH_PARTS = {"generated", "__generated__", "gen"}


def detect_language(path):

    extension = Path(path).suffix.lower()

    return LANGUAGE_MAP.get(extension, "Unknown")


# --------------------------------------------------
# 2. DEPENDENCY EXTRACTION
# --------------------------------------------------

def extract_dependencies(files):
    return sorted(get_manifest_data(files))


# --------------------------------------------------
# 3. REPOSITORY FILE ANALYSIS
# --------------------------------------------------

def analyze_repository_files(files):

    language_counts = {}
    source_files = []

    for file in files:

        path = file["path"]
        normalized_path = path.replace("\\", "/").lower()
        path_parts = normalized_path.split("/")
        language = detect_language(path)

        if (
            language == "Unknown"
            or path_parts[-1] in _NON_SOURCE_FILENAMES
            or any(
                part in _TEST_PATH_PARTS or "testing" in part
                for part in path_parts
            )
            or any(part in _GENERATED_PATH_PARTS for part in path_parts)
            or ".test." in path_parts[-1]
            or ".spec." in path_parts[-1]
            or ".generated." in path_parts[-1]
            or path_parts[-1].endswith((".snap", ".snapshot", ".min.js", ".min.css"))
        ):
            continue

        language_counts[language] = (
            language_counts.get(language, 0) + 1
        )

        source_files.append({
            "path": path,
            "language": language,
            "size": file.get("size", len(file.get("content", "")))
        })

    dependencies = extract_dependencies(files)

    return {
        "total_files_analyzed": len(source_files),
        "languages": language_counts,
        "dependencies": dependencies,
        "source_files": source_files
    }
