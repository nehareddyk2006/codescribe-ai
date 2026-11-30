from code_parser import analyze_source_file
from code_parser import is_analyzable_source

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
        if not is_analyzable_source(path):
            continue

        content = file["content"]

        result = analyze_source_file(path, content)
        analyzed_files.append({
            "path": path,
            "language": result["language"],
            "classes": result["classes"],
            "functions": result["functions"],
            "imports": result["imports"],
            "interfaces": result.get("interfaces", []),
            "parse_status": result.get("parse_status", "complete"),
            "has_syntax_errors": result.get("has_syntax_errors", False),
            "parse_errors": result.get("parse_errors", []),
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