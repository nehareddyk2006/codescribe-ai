from tree_sitter_language_pack import get_parser

parser = get_parser("javascript")

source_code = """
const calculateTotal = (price, quantity) => {
    return price * quantity;
};

const greet = (name) => {
    return `Hello ${name}`;
};
"""

tree = parser.parse(source_code.encode("utf-8"))

print(tree.root_node)