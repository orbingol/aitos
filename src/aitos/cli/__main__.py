"""Allow ``python -m aitos.cli``.

Python runs this module for ``python -m aitos.cli`` and calls ``main`` in
``aitos.cli.app``. The console script calls that same function.
"""

from aitos.cli.app import main

if __name__ == "__main__":
    main()
