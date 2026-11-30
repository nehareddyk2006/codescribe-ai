from tree_sitter_language_pack import get_parser

parser = get_parser("typescript")

source_code = """
import { useState } from 'react';

interface User {
    name: string;
    age: number;
}

class UserService {
    getUser(id: number): User {
        return { name: "Sam", age: id };
    }
}

const greet = (name: string): string => {
    return `Hello ${name}`;
};
"""

tree = parser.parse(source_code.encode("utf-8"))

print(tree.root_node)