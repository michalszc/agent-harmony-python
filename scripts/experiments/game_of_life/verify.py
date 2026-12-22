"""Check the four Python comparison models without native controls or Git."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from benchmark_game_of_life import measure
from compare import python_variants


def main() -> None:
    with TemporaryDirectory() as folder:
        variants = python_variants(Path(folder))
        assert set(variants) == {
            "python_original",
            "python_index",
            "python_mask",
            "python_final",
        }
        for name, path in variants.items():
            source = path.read_text()
            assert ("model.flat_counts[self.index]" in source) == (
                name in {"python_index", "python_final"}
            )
            assert ("bytes([cell.alive" in source) == (
                name in {"python_mask", "python_final"}
            )
            result = measure(path, 10, 10, False)
            assert (
                result["sha256"]
                == "c2a42310b3c776ec6e0e13ff396b92d387949eea0ba94e42f9f645e9a8fd8067"
            )


if __name__ == "__main__":
    main()
