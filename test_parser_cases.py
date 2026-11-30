
from code_parser import parse_javascript_code


test_cases = {
    "normal_function": """
function greet(name) {
    return "Hello " + name;
}
""",

    "arrow_function": """
const add = (a, b) => {
    return a + b;
};
""",

    "object_method": """
const user = {
    getName() {
        return "Neha";
    }
};
""",

    "class_method": """
class User {
    getName() {
        return "Neha";
    }
}
"""
}


for case_name, source_code in test_cases.items():
    print(f"\nTEST: {case_name}")
    print("=" * 40)

    result = parse_javascript_code(source_code)

    print("Functions:", result["functions"])
    print("Classes:", result["classes"])
    print("Interfaces:", result["interfaces"])
