"""Run the zero-fixture pytest-style tests without pytest installed."""
import importlib.util
from pathlib import Path


def main():
    count = 0
    for path in sorted(Path("tests").glob("test_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for name in sorted(vars(module)):
            if name.startswith("test_") and callable(getattr(module, name)):
                getattr(module, name)()
                print(f"PASS {path.name}::{name}")
                count += 1
    print(f"{count} passed")


if __name__ == "__main__":
    main()
