import { parse } from "hermes-parser";

let input = "";

for await (const chunk of process.stdin) {
    input += chunk;
}

function getName(node) {
    if (!node) return "anonymous";

    if (node.type === "Identifier") {
        return node.name;
    }

    if (node.type === "PrivateName") {
        return node.id?.name || "private";
    }

    return "anonymous";
}

function getParameters(params = []) {
    return params.map((param) => {
        if (param.type === "Identifier") {
            return param.name;
        }

        if (param.type === "RestElement") {
            return "..." + getName(param.argument);
        }

        if (param.type === "AssignmentPattern") {
            return getName(param.left);
        }

        if (param.type === "ObjectPattern") return "{...}";
        if (param.type === "ArrayPattern") return "[...]";

        return "unknown";
    });
}

function analyze(source, language) {
    const ast = parse(source, {
        sourceType: "unambiguous",
        flow: "all",
        enableExperimentalComponentSyntax: true
    });

    const classes = [];
    const functions = [];
    const interfaces = [];
    const imports = [];

    function addFunction(name, params, line, className = null) {
        functions.push({
            name,
            parameters: getParameters(params),
            class: className,
            line: line || null
        });
    }

    function visit(node, className = null) {
        if (!node || typeof node !== "object") return;

        if (node.type === "ImportDeclaration") {
            imports.push({
                source: node.source?.value || "",
                names: (node.specifiers || []).map(
                    (specifier) => getName(
                        specifier.local || specifier.imported
                    )
                )
            });
            return;
        }

        if (
            node.type === "ClassDeclaration" ||
            node.type === "ClassExpression"
        ) {
            const name = getName(node.id);
            const methods = node.body?.body || [];

            classes.push({
                name,
                methods: methods
                    .filter((item) => item.type === "MethodDefinition")
                    .map((item) => getName(item.key))
            });

            for (const method of methods) {
                visit(method, name);
            }
            return;
        }

        if (node.type === "MethodDefinition") {
            if (node.value) {
                addFunction(
                    getName(node.key),
                    node.value.params,
                    node.loc?.start?.line,
                    className
                );
                visit(node.value.body, className);
            }
            return;
        }

        if (
            node.type === "Property" &&
            node.value &&
            (
                node.value.type === "ArrowFunctionExpression" ||
                node.value.type === "FunctionExpression"
            )
        ) {
            addFunction(
                getName(node.key),
                node.value.params,
                node.value.loc?.start?.line,
                className
            );
            visit(node.value.body, className);
            return;
        }

        if (node.type === "FunctionDeclaration") {
            addFunction(
                getName(node.id),
                node.params,
                node.loc?.start?.line,
                className
            );

            visit(node.body, className);
            return;
        }

        if (
            node.type === "ArrowFunctionExpression" ||
            node.type === "FunctionExpression"
        ) {
            addFunction(
                "anonymous",
                node.params,
                node.loc?.start?.line,
                className
            );

            visit(node.body, className);
            return;
        }

        if (node.type === "VariableDeclarator") {
            const init = node.init;

            if (
                init?.type === "ArrowFunctionExpression" ||
                init?.type === "FunctionExpression"
            ) {
                addFunction(
                    getName(node.id),
                    init.params,
                    init.loc?.start?.line,
                    className
                );

                visit(init.body, className);
            } else {
                visit(init, className);
            }
            return;
        }

        if (node.type === "InterfaceDeclaration") {
            interfaces.push({
                name: getName(node.id)
            });
        }

        for (const [key, value] of Object.entries(node)) {
            if (["loc", "tokens", "comments"].includes(key)) continue;

            if (Array.isArray(value)) {
                for (const child of value) {
                    if (child && typeof child === "object") {
                        visit(child, className);
                    }
                }
            } else if (value && typeof value === "object") {
                visit(value, className);
            }
        }
    }

    for (const node of ast.body || []) {
        visit(node);
    }

    return {
        language,
        classes,
        functions,
        interfaces,
        imports,
        has_syntax_errors: false,
        parse_status: "complete",
        parse_errors: []
    };
}

let inputLanguage = "JavaScript";

try {
    const { source, language } = JSON.parse(input);
    inputLanguage = language || inputLanguage;

    const result = analyze(source, inputLanguage);

    process.stdout.write(JSON.stringify(result));
} catch (error) {
    process.stdout.write(JSON.stringify({
        language: inputLanguage,
        classes: [],
        functions: [],
        interfaces: [],
        imports: [],
        has_syntax_errors: true,
        parse_status: "failed",
        parse_errors: [error.message]
    }));
}
