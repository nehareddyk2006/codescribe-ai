from code_parser import analyze_source_file

python_code = """
class User:
    def get_name(self, user_id):
        return user_id
"""

javascript_code = """
const greet = (name) => {
    return name;
};
"""

typescript_code = """
interface User {
    name: string;
}

const greet = (name: string): string => {
    return name;
};
"""

test_cases = [
    ("user.py", python_code),
    ("app.js", javascript_code),
    ("user.ts", typescript_code)
]

for path, code in test_cases:
    result = analyze_source_file(path, code)

    print(f"\\nAnalyzing: {path}")
    print(result)