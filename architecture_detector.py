import json
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path


FRAMEWORKS = {
    "Frontend": {
        "React": ["react"],
        "Next.js": ["next"],
        "Vue": ["vue", "@vue/"],
        "Angular": ["@angular/core"],
        "Svelte": ["svelte", "@sveltejs/kit"],
        "Nuxt": ["nuxt"],
        "Astro": ["astro"],
        "Solid": ["solid-js"],
    },
    "Backend": {
        "Express": ["express"],
        "FastAPI": ["fastapi"],
        "Django": ["django"],
        "Flask": ["flask"],
        "Spring Boot": ["spring-boot", "org.springframework.boot"],
        "NestJS": ["@nestjs/core"],
        "Koa": ["koa"],
        "Fastify": ["fastify"],
        "Hono": ["hono"],
        "Gin": ["github.com/gin-gonic/gin"],
        "Echo": ["github.com/labstack/echo"],
        "Actix Web": ["actix-web"],
        "Laravel": ["laravel/framework"],
        "Symfony": ["symfony/framework-bundle"],
        "Ruby on Rails": ["rails"],
        "ASP.NET Core": ["microsoft.aspnetcore.app"],
    },
    "Full-stack": {
        "Remix": ["@remix-run/react", "@remix-run/node"],
    },
}

_REQUIREMENT_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)")
_GRADLE_COORDINATE = re.compile(
    r"""(?:implementation|api|runtimeOnly|compileOnly|testImplementation)\s*
        \(?\s*["']([^"']+)["']""",
    re.IGNORECASE | re.VERBOSE,
)


def normalize_dependency_name(name):
    """Normalize names while preserving npm scopes and ecosystem coordinates."""
    normalized = str(name).strip().lower()
    normalized = re.sub(r"(?<!@)[_.]+", "-", normalized)
    return re.sub(r"-+", "-", normalized)


def _toml_dependency_names(data, filename):
    names = []

    def add_mapping(mapping):
        if isinstance(mapping, dict):
            names.extend(mapping.keys())

    def add_requirement_list(requirements):
        if isinstance(requirements, list):
            for requirement in requirements:
                match = _REQUIREMENT_NAME.match(str(requirement))
                if match:
                    names.append(match.group(1))

    lowered_filename = filename.lower()
    if lowered_filename == "pipfile":
        add_mapping(data.get("packages"))
        add_mapping(data.get("dev-packages"))
    elif lowered_filename == "cargo.toml":
        for section in ("dependencies", "dev-dependencies", "build-dependencies"):
            add_mapping(data.get(section))
        for target in data.get("target", {}).values():
            if isinstance(target, dict):
                for section in ("dependencies", "dev-dependencies", "build-dependencies"):
                    add_mapping(target.get(section))
    else:
        project = data.get("project", {})
        if isinstance(project, dict):
            add_requirement_list(project.get("dependencies"))
            optional = project.get("optional-dependencies", {})
            if isinstance(optional, dict):
                for requirements in optional.values():
                    add_requirement_list(requirements)

        poetry = data.get("tool", {}).get("poetry", {})
        if isinstance(poetry, dict):
            for section in ("dependencies", "dev-dependencies"):
                dependencies = poetry.get(section)
                if isinstance(dependencies, dict):
                    names.extend(
                        name for name in dependencies if name.lower() != "python"
                    )
            groups = poetry.get("group", {})
            if isinstance(groups, dict):
                for group in groups.values():
                    if isinstance(group, dict):
                        add_mapping(group.get("dependencies"))

    return names


def _manifest_dependencies(path, content):
    """Return normalized dependencies parsed from one supported manifest."""
    filename = Path(path).name
    lowered = filename.lower()
    names = []

    if lowered == "package.json":
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("package.json must contain a JSON object")
        for section in (
            "dependencies",
            "devDependencies",
            "peerDependencies",
            "optionalDependencies",
        ):
            section_data = data.get(section, {})
            if isinstance(section_data, dict):
                names.extend(section_data.keys())

    elif lowered.startswith("requirements") and lowered.endswith((".txt", ".in")):
        for line in content.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "-")):
                continue
            match = _REQUIREMENT_NAME.match(stripped)
            if match:
                names.append(match.group(1))

    elif lowered.endswith(".toml"):
        names.extend(_toml_dependency_names(tomllib.loads(content), filename))

    elif lowered == "go.mod":
        in_require_block = False
        for line in content.splitlines():
            stripped = line.split("//", 1)[0].strip()
            if stripped.startswith("require ("):
                in_require_block = True
                continue
            if in_require_block and stripped == ")":
                in_require_block = False
                continue
            if not stripped or stripped.startswith(("module ", "go ", "toolchain ")):
                continue
            if stripped.startswith("require "):
                stripped = stripped[len("require "):].strip()
            elif not in_require_block:
                continue
            module = stripped.split()[0].strip("()")
            if module:
                names.append(module)

    elif lowered in {
        "pom.xml", "directory.build.props", "directory.packages.props"
    } or lowered.endswith((".csproj", ".fsproj", ".vbproj")):
        root = ET.fromstring(content)
        if "Microsoft.NET.Sdk.Web" in root.attrib.get("Sdk", ""):
            names.append("Microsoft.AspNetCore.App")
        for dependency in root.iter():
            tag = dependency.tag.rsplit("}", 1)[-1].lower()
            if tag == "packagereference":
                package = dependency.attrib.get("Include")
                if package:
                    names.append(package)
                continue
            if tag == "frameworkreference":
                package = dependency.attrib.get("Include")
                if package:
                    names.append(package)
                continue
            if tag != "dependency":
                continue
            fields = {
                child.tag.rsplit("}", 1)[-1]: (child.text or "").strip()
                for child in dependency
            }
            artifact = fields.get("artifactId")
            group = fields.get("groupId", "")
            if artifact:
                names.append(artifact)
                if group:
                    names.append(f"{group}:{artifact}")

    elif lowered.startswith("build.gradle"):
        names.extend(
            match.group(1).split(":")[-1]
            for match in _GRADLE_COORDINATE.finditer(content)
        )
        if "org.springframework.boot" in content:
            names.append("spring-boot")

    elif lowered == "composer.json":
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("composer.json must contain a JSON object")
        for section in ("require", "require-dev"):
            section_data = data.get(section, {})
            if isinstance(section_data, dict):
                names.extend(section_data.keys())

    elif lowered == "gemfile":
        names.extend(
            match.group(1)
            for match in re.finditer(
                r"""^\s*gem\s+["']([^"']+)["']""",
                content,
                re.MULTILINE,
            )
        )

    elif lowered == "setup.py":
        install_requires = re.search(
            r"install_requires\s*=\s*\[(.*?)\]",
            content,
            re.DOTALL,
        )
        if install_requires:
            names.extend(
                match.group(1)
                for match in re.finditer(
                    r"""["']([A-Za-z0-9][A-Za-z0-9_.-]*)""",
                    install_requires.group(1),
                )
            )

    elif lowered == "setup.cfg":
        in_install_requires = False
        for line in content.splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                in_install_requires = False
            elif re.match(r"install_requires\s*=", stripped, re.IGNORECASE):
                inline_requirements = stripped.split("=", 1)[1].strip()
                in_install_requires = not inline_requirements
                match = _REQUIREMENT_NAME.match(inline_requirements)
                if match:
                    names.append(match.group(1))
            elif in_install_requires and line[:1].isspace() and stripped:
                match = _REQUIREMENT_NAME.match(stripped)
                if match:
                    names.append(match.group(1))
            elif stripped:
                in_install_requires = False

    elif lowered == "pubspec.yaml":
        in_dependencies = False
        for line in content.splitlines():
            if line.strip() in {"dependencies:", "dev_dependencies:"}:
                in_dependencies = True
                continue
            if line and not line[0].isspace():
                in_dependencies = False
            if in_dependencies:
                match = re.match(r"\s{2}([A-Za-z0-9_-]+)\s*:", line)
                if match:
                    names.append(match.group(1))

    elif lowered == "mix.exs":
        names.extend(
            match.group(1)
            for match in re.finditer(r"\{\s*:([a-zA-Z0-9_]+)\s*,", content)
        )

    return {
        normalize_dependency_name(name)
        for name in names
        if normalize_dependency_name(name)
    }


def _collect_manifest_data(files):
    dependencies = set()
    evidence = {}
    errors = []

    for file in files:
        path = file.get("path", "")
        content = file.get("content", "")
        filename = Path(path).name.lower()
        is_supported_manifest = (
            filename == "package.json"
            or (
                filename.startswith("requirements")
                and filename.endswith((".txt", ".in"))
            )
            or filename in {
                "pyproject.toml", "pipfile", "cargo.toml", "go.mod",
                "pom.xml", "build.gradle", "build.gradle.kts",
                "composer.json", "gemfile", "setup.py", "setup.cfg",
                "pubspec.yaml", "mix.exs", "directory.build.props",
                "directory.packages.props"
            }
            or filename.endswith((".csproj", ".fsproj", ".vbproj"))
        )
        if not is_supported_manifest:
            continue

        try:
            manifest_dependencies = _manifest_dependencies(path, content)
        except (json.JSONDecodeError, tomllib.TOMLDecodeError, ET.ParseError, TypeError, ValueError) as error:
            errors.append({
                "path": path,
                "error": str(error),
            })
            continue

        for dependency in manifest_dependencies:
            dependencies.add(dependency)
            evidence.setdefault(dependency, set()).add(f"{path}: {dependency}")

        project_name = None
        if filename == "package.json":
            manifest = json.loads(content)
            project_name = manifest.get("name")
        elif filename == "pyproject.toml":
            manifest = tomllib.loads(content)
            project = manifest.get("project", {})
            poetry = manifest.get("tool", {}).get("poetry", {})
            if isinstance(project, dict):
                project_name = project.get("name")
            if not project_name and isinstance(poetry, dict):
                project_name = poetry.get("name")

        if isinstance(project_name, str) and project_name.strip():
            normalized_name = normalize_dependency_name(project_name)
            evidence.setdefault(normalized_name, set()).add(
                f"{path} project name: {normalized_name}"
            )

    return dependencies, evidence, errors


def get_manifest_data(files):
    """Return normalized dependencies parsed from supported manifests."""
    dependencies, _, _ = _collect_manifest_data(files)
    return dependencies


def _dependency_matches(dependency, package):
    package = normalize_dependency_name(package)
    if (
        dependency == package
        or dependency.endswith("/" + package)
        or dependency.startswith(package + "/")
    ):
        return True
    if package == "spring-boot":
        return (
            dependency.startswith("spring-boot-")
            or ":spring-boot-" in dependency
            or dependency == "org.springframework.boot"
        )
    if package.endswith("/"):
        return dependency.startswith(package)
    return dependency.endswith(":" + package)


def detect_frameworks(dependencies, dependency_sources=None):
    """Identify frameworks, retaining the manifest evidence for each match."""
    normalized_dependencies = {
        normalize_dependency_name(dependency) for dependency in dependencies
    }
    dependency_sources = dependency_sources or {}
    detected = []

    for category, frameworks in FRAMEWORKS.items():
        for framework, packages in frameworks.items():
            matches = []
            for dependency in sorted(normalized_dependencies):
                if any(_dependency_matches(dependency, package) for package in packages):
                    matches.extend(
                        dependency_sources.get(dependency, (dependency,))
                    )
            if matches:
                detected.append({
                    "name": framework,
                    "category": category,
                    "evidence": sorted(set(matches)),
                })

    return detected


def detect_project_type(frameworks):
    """Estimate the overall project type from detected framework evidence."""
    categories = {framework["category"] for framework in frameworks}

    if "Full-stack" in categories or {"Frontend", "Backend"} <= categories:
        return "Full-stack"
    if "Frontend" in categories:
        return "Frontend"
    if "Backend" in categories:
        return "Backend"
    return "Unknown"


def detect_entry_points(files):
    """Find conventional application entry points in repository paths."""
    detected = []
    seen = set()

    for file in files:
        path = file.get("path", "").replace("\\", "/").lstrip("./")
        lowered = path.lower()
        path_parts = lowered.split("/")
        filename = path_parts[-1]
        is_root_path = len(path_parts) == 1
        is_application_path = any(
            part in {
                "src", "app", "pages", "components", "routes",
                "api", "lib", "backend", "server", "cmd", "internal",
            }
            for part in path_parts
        )
        category = None

        is_next_entry = (
            filename.startswith("page.")
            and ("/app/" in f"/{lowered}" or lowered.startswith("app/"))
        ) or (
            filename in {"index.js", "index.jsx", "index.ts", "index.tsx"}
            and ("/pages/" in f"/{lowered}" or lowered.startswith("pages/"))
        )

        if is_next_entry:
            category = "Next.js"
        elif filename in {
            "main.py", "app.py", "manage.py", "wsgi.py", "asgi.py"
        }:
            category = "Python"
        elif filename in {
            "index.js", "index.jsx", "index.ts", "index.tsx",
            "main.js", "main.jsx", "main.ts", "main.tsx",
            "server.js", "server.jsx", "server.ts", "server.tsx",
        } and (is_root_path or is_application_path):
            category = "JavaScript"
            if filename in {"index.jsx", "index.tsx", "main.jsx", "main.tsx"}:
                category = "React"
        elif filename in {"main.java", "application.java"} and "/src/main/java/" in f"/{lowered}":
            category = "Java"
        elif filename == "index.php" and (is_root_path or "public" in path_parts):
            category = "PHP"
        elif filename == "main.go":
            category = "Go"
        elif filename == "main.rs":
            category = "Rust"
        elif filename in {"program.cs", "startup.cs"}:
            category = "C#"
        if category and path not in seen:
            detected.append({
                "path": path,
                "category": category,
                "evidence": "Matches a conventional entry-point location",
            })
            seen.add(path)

    return detected


def detect_architecture(files):
    """Analyze supported manifests and conventional entry points."""
    dependencies, evidence, manifest_errors = _collect_manifest_data(files)
    framework_evidence = dependencies.union(evidence)
    frameworks = detect_frameworks(framework_evidence, evidence)

    return {
        "project_type": detect_project_type(frameworks),
        "frameworks": frameworks,
        "dependency_count": len(dependencies),
        "entry_points": detect_entry_points(files),
        "manifest_errors": manifest_errors,
    }
