
import json
from pathlib import Path


# --------------------------------------------------
# 1. PROGRAMMING LANGUAGE DETECTION
# --------------------------------------------------

LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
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
    ".sh": "Shell"
}


def detect_language(path):

    extension = Path(path).suffix.lower()

    return LANGUAGE_MAP.get(extension, "Unknown")


# --------------------------------------------------
# 2. DEPENDENCY EXTRACTION
# --------------------------------------------------

def extract_dependencies(files):

    dependencies = set()

    for file in files:

        filename = Path(file["path"]).name
        content = file["content"]

        # JavaScript dependencies
        if filename == "package.json":

            try:
                data = json.loads(content)

                for section in [
                    "dependencies",
                    "devDependencies"
                ]:
                    dependencies.update(
                        data.get(section, {}).keys()
                    )

            except json.JSONDecodeError:
                continue

        # Python dependencies
        elif filename == "requirements.txt":

            for line in content.splitlines():

                line = line.strip()

                if not line or line.startswith("#"):
                    continue

                dependency = (
                    line.split("==")[0]
                    .split(">=")[0]
                    .split("<=")[0]
                    .split("~=")[0]
                    .strip()
                )

                if dependency:
                    dependencies.add(dependency)

    return sorted(dependencies)


# --------------------------------------------------
# 3. REPOSITORY FILE ANALYSIS
# --------------------------------------------------

def analyze_repository_files(files):

    language_counts = {}
    source_files = []

    for file in files:

        path = file["path"]
        language = detect_language(path)

        if language == "Unknown":
            continue

        language_counts[language] = (
            language_counts.get(language, 0) + 1
        )

        source_files.append({
            "path": path,
            "language": language,
            "size": file["size"]
        })

    dependencies = extract_dependencies(files)

    return {
        "total_files_analyzed": len(files),
        "languages": language_counts,
        "dependencies": dependencies,
        "source_files": source_files
    }
