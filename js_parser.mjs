
import { parse } from "@babel/parser";

let input = "";

for await (const chunk of process.stdin) {
    input += chunk;
}
let detectedLanguage = "Unknown";
try {
    const { source, language } = JSON.parse(input);
    detectedLanguage = language;

    const plugins =
        language === "TypeScript"
            ? ["typescript", "jsx"]
            : ["flow", "jsx"];

    const ast = parse(source, {
        sourceType: "unambiguous",
        plugins,
        errorRecovery: true
    });

    const classes = [];
    const functions = [];
    const interfaces = [];
    const imports = [];

    function getName(node) {
        if (!node) return null;

        if (node.type === "Identifier") {
            return node.name;
        }

        if (node.type === "PrivateName") {
            return `#${node.id.name}`;
        }

        if (node.name) return node.name;
        if (node.value !== undefined) return String(node.value);

        return null;
    }

    function getParameters(params) {
        return params.map(param => {
            if (param.type === "Identifier") {
                return param.name;
            }

            if (param.type === "AssignmentPattern") {
                return getName(param.left) || "parameter";
            }

            if (param.type === "RestElement") {
                return "..." + (getName(param.argument) || "parameter");
            }

            return source.slice(param.start, param.end);
        });
    }

    function addFunction(name, node, currentClass = null) {
        if (!name) return;

        functions.push({
            name,
            parameters: getParameters(node.params || []),
            class: currentClass,
            line: node.loc?.start.line ?? null
        });
    }

    function visit(node, currentClass = null) {
        if (!node || typeof node !== "object") return;

        if (Array.isArray(node)) {
            for (const child of node) {
                visit(child, currentClass);
            }
            return;
        }

        switch (node.type) {
            case "ClassDeclaration":
            case "ClassExpression": {
                const name =
                    getName(node.id) ||
                    "AnonymousClass";

                classes.push({
                    name,
                    line: node.loc?.start.line ?? null
                });

                visit(node.body, name);
                return;
            }

            case "FunctionDeclaration": {
                addFunction(getName(node.id), node);
                visit(node.body, null);
                return;
            }

            case "ClassMethod":
            case "ClassPrivateMethod":
            case "ObjectMethod": {
                addFunction(
                    getName(node.key),
                    node,
                    node.type === "ObjectMethod" ? null : currentClass
                );

                visit(node.body, null);
                return;
            }

            case "VariableDeclarator": {
                const init = node.init;

                if (
                    init &&
                    ["ArrowFunctionExpression", "FunctionExpression"].includes(init.type)
                ) {
                    addFunction(getName(node.id), init);
                    visit(init.body, null);
                } else {
                    visit(init, currentClass);
                }

                return;
            }

            case "AssignmentExpression": {
                const right = node.right;

                if (
                    right &&
                    ["ArrowFunctionExpression", "FunctionExpression"].includes(right.type) &&
                    node.left.type === "Identifier"
                ) {
                    addFunction(node.left.name, right);
                    visit(right.body, null);
                } else {
                    visit(right, currentClass);
                }

                visit(node.left, currentClass);
                return;
            }

            case "InterfaceDeclaration":
            case "TSInterfaceDeclaration": {
                const name = getName(node.id);

                if (name) {
                    interfaces.push(name);
                }

                break;
            }

            case "ImportDeclaration": {
                imports.push(source.slice(node.start, node.end));
                return;
            }
        }

        for (const [key, value] of Object.entries(node)) {
            if (
                [
                    "loc",
                    "start",
                    "end",
                    "extra",
                    "comments",
                    "leadingComments",
                    "trailingComments",
                    "innerComments",
                    "tokens",
                    "errors"
                ].includes(key)
            ) {
                continue;
            }

            if (value && typeof value === "object") {
                visit(value, currentClass);
            }
        }
    }

    visit(ast.program);

    const hasSyntaxErrors = ast.errors.length > 0;

    console.log(JSON.stringify({
        language,
        classes,
        functions,
        interfaces,
        imports,
        has_syntax_errors: hasSyntaxErrors,
        parse_status: hasSyntaxErrors ? "partial" : "complete",
        parse_errors: ast.errors.map(error => error.message)
    }));

} catch (error) {
    console.log(JSON.stringify({
        language: detectedLanguage,
        classes: [],
        functions: [],
        interfaces: [],
        imports: [],
        has_syntax_errors: true,
        parse_status: "failed",
        parse_errors: [error.message]
    }));
}
