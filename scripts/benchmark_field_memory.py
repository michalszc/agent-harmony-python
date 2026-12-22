"""Report process peak RSS at field lifecycle boundaries on macOS and Linux."""

import sys

from benchmark_field import MEMORY, main

if __name__ == "__main__":
    if sys.platform == "win32":
        sys.exit("RSS measurements require macOS or Linux")
    main(MEMORY)
