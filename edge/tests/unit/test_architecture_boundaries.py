import ast
from pathlib import Path
import unittest


class ArchitectureBoundaryTests(unittest.TestCase):
    def test_application_domain_and_ports_do_not_import_adapters(self) -> None:
        package_root = Path(__file__).parents[2] / "src" / "hydrobox_edge"
        violations: list[str] = []
        for layer in ("application", "domain", "ports"):
            for path in sorted((package_root / layer).rglob("*.py")):
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom):
                        module = node.module or ""
                        if module == "adapters" or module.startswith("adapters."):
                            violations.append(f"{path.name}:{node.lineno}:{module}")
                        if module == "hydrobox_edge.adapters" or module.startswith(
                            "hydrobox_edge.adapters."
                        ):
                            violations.append(f"{path.name}:{node.lineno}:{module}")
                    elif isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name == "hydrobox_edge.adapters" or alias.name.startswith(
                                "hydrobox_edge.adapters."
                            ):
                                violations.append(f"{path.name}:{node.lineno}:{alias.name}")

        self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()
