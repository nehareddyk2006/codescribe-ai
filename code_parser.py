from tree_sitter_language_pack import get_parser
from pathlib import Path
import json
import subprocess


SOURCE_CODE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"
}
TEST_PATH_PARTS = {
    "test", "tests", "__tests__", "fixture", "fixtures", "example",
    "examples", "benchmark", "benchmarks", "__fixtures__",
    "snapshot", "snapshots", "__snapshots__"
}
GENERATED_PATH_PARTS = {"generated", "__generated__", "gen"}


def is_analyzable_source(path):
    """Return whether a path is supported application source, not a fixture."""
    normalized = path.replace("\\", "/").lower()
    parts = normalized.split("/")
    filename = parts[-1]
    return (
        Path(filename).suffix in SOURCE_CODE_EXTENSIONS
        and not any(part in TEST_PATH_PARTS or "testing" in part for part in parts)
        and not any(part in GENERATED_PATH_PARTS for part in parts)
        and ".test." not in filename
        and ".spec." not in filename
        and ".generated." not in filename
        and not filename.startswith("test_")
        and not filename.endswith((".snap", ".snapshot", ".min.js", ".min.css"))
        and filename not in {"setup.py", "conftest.py"}
    )


# Create a parser specifically for Python
parser = get_parser("python")


def parse_python_code(source_code):
    """
    Parse Python source code and extract:
    - Classes
    - Functions
    - Function parameters
    - Imports
    """

    # Convert source code into bytes because Tree-sitter expects bytes
    source_bytes = source_code.encode("utf-8")

    # Generate the syntax tree
    tree = parser.parse(source_bytes)

    # Root node represents the entire file
    root_node = tree.root_node

    classes = []
    functions = []
    imports = []
    interfaces = []
    parse_errors = []

    def collect_parse_errors(node):
        if node.is_error or node.is_missing:
            parse_errors.append(
                f"{node.type} at "
                f"({node.start_point.row + 1}:{node.start_point.column + 1})"
            )
        for child in node.children:
            collect_parse_errors(child)

    def get_node_text(node):
        return source_bytes[node.start_byte:node.end_byte].decode("utf-8")

    def extract_parameters(parameter_node):
        parameters = []

        if parameter_node is None:
            return parameters

        for child in parameter_node.named_children:

            # Regular parameter
            if child.type == "identifier":
                parameters.append(get_node_text(child))

            # Parameters with default values
            elif child.type in {
                "default_parameter",
                "typed_default_parameter"
            }:
                name_node = child.child_by_field_name("name")

                if name_node:
                    parameters.append(get_node_text(name_node))

            # Type-annotated parameters
            elif child.type == "typed_parameter":
                name_node = child.child_by_field_name("name")

                if name_node:
                    parameters.append(get_node_text(name_node))

            # *args and **kwargs
            elif child.type in {
                "list_splat",
                "dictionary_splat"
            }:
                parameters.append(get_node_text(child))

        return parameters

    def walk(node, current_class=None):

        # ------------------------------
        # CLASS DETECTION
        # ------------------------------

        if node.type == "class_definition":

            name_node = node.child_by_field_name("name")

            if name_node:
                class_name = get_node_text(name_node)

                classes.append({
                    "name": class_name,
                    "line": node.start_point.row + 1
                })

                # Traverse class contents
                for child in node.named_children:
                    walk(child, current_class=class_name)

                return

        # ------------------------------
        # FUNCTION DETECTION
        # ------------------------------

        elif node.type == "function_definition":

            name_node = node.child_by_field_name("name")
            parameters_node = node.child_by_field_name("parameters")

            if name_node:
                functions.append({
                    "name": get_node_text(name_node),
                    "parameters": extract_parameters(parameters_node),
                    "class": current_class,
                    "line": node.start_point.row + 1
                })

        # ------------------------------
        # IMPORT DETECTION
        # ------------------------------

        elif node.type in {
            "import_statement",
            "import_from_statement"
        }:

            imports.append(get_node_text(node))

        # Continue recursively through children
        for child in node.named_children:
            walk(child, current_class=current_class)

    walk(root_node)
    if root_node.has_error:
        collect_parse_errors(root_node)

    return {
        "language": "Python",
        "classes": classes,
        "functions": functions,
        "imports": imports,
        "interfaces": interfaces,
        "has_syntax_errors": root_node.has_error,
        "parse_status": "partial" if root_node.has_error else "complete",
        "parse_errors": parse_errors,
    }

def parse_javascript_code_with_parser(source_code, language="JavaScript"):
    parser_script = Path(__file__).with_name("js_parser.mjs")
    input_data = {
        "source": source_code,
        "language": language
    }

    try:
        result = subprocess.run(
            ["node", str(parser_script)],
            input=json.dumps(input_data),
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode != 0:
            raise RuntimeError(result.stderr)

        parsed_result = json.loads(result.stdout)
        if parsed_result.get("parse_status") != "complete":
            print(
                f"\nBABEL ERROR in {language}:",
                parsed_result.get("parse_errors", [])
            )
        return parsed_result
    except Exception as error:
        print(f"\nPARSER FAILURE in {language}: {error}")
        return {
            "language": language,
            "classes": [],
            "functions": [],
            "interfaces": [],
            "imports": [],
            "has_syntax_errors": True,
            "parse_status": "failed",
            "parse_errors": [str(error)]
        }

def parse_javascript_code(source_code):
    return parse_javascript_code_with_parser(
        source_code,
        "javascript"
    )
def analyze_source_file(path, source_code):
    extension = Path(path).suffix.lower()

    if extension == ".py":
        return parse_python_code(source_code)
    elif extension in {".js", ".jsx", ".mjs", ".cjs"}:
        return parse_javascript_code(source_code)
    elif extension in {".ts", ".tsx"}:
        return parse_javascript_code_with_parser(
            source_code,
            "TypeScript"
        )

    return {
        "language": "Unsupported",
        "classes": [],
        "functions": [],
        "interfaces": [],
        "imports": [],
        "has_syntax_errors": False,
        "parse_status": "unsupported",
        "parse_errors": []
    }

