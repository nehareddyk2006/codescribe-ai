from code_parser import analyze_source_file
import re

def analyze_repository_structure(files):
    """
    Analyze all retrieved source files
    and combine their structural information.
    """

    analyzed_files = []

    total_classes = 0
    total_functions = 0
    total_interfaces = 0

    for file in files:

        path = file["path"]
        content = file["content"]

        result = analyze_source_file(path, content)
        if result.get("parse_status") not in (None, "complete"):
            print(f"\nFILE WITH PARSING ISSUES: {path}")
            print("STATUS:", result.get("parse_status"))

            for error in result.get("parse_errors", []):
                print("ERROR:", error)

                match = re.search(r"\((\d+):(\d+)\)", error)

                if match:
                    line_number = int(match.group(1))
                    lines = content.splitlines()

                    start = max(0, line_number - 3)
                    end = min(len(lines), line_number + 2)

                    for index in range(start, end):
                        print(f"{index + 1}: {lines[index]}")

        analyzed_files.append({
            "path": path,
            "language": result["language"],
            "classes": result["classes"],
            "functions": result["functions"],
            "imports": result["imports"],
            "interfaces": result.get("interfaces", []),
            "parse_status": result.get("parse_status", "complete"),
            "has_syntax_errors": result.get("has_syntax_errors", False),
        })

        total_classes += len(result["classes"])
        total_functions += len(result["functions"])
        total_interfaces += len(result.get("interfaces", []))

    return {
        "total_files_analyzed": len(analyzed_files),
        "total_classes": total_classes,
        "total_functions": total_functions,
        "total_interfaces": total_interfaces,
        "files": analyzed_files
    }