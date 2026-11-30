from code_parser import parse_javascript_code

sample_code = """
import React from 'react';

class UserService {
    getUser(id) {
        return id;
    }
}

function calculateTotal(price, quantity) {
    return price * quantity;
}

const greet = (name) => {
    return `Hello ${name}`;
};

const multiply = (a, b) => a * b;
"""

result = parse_javascript_code(sample_code)

print("\nJAVASCRIPT STRUCTURE ANALYSIS\n")

print("Classes:", result["classes"])

print("\nFunctions:")
for function in result["functions"]:
    print(function)

print("\nImports:", result["imports"])