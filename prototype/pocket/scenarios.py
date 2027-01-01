"""PROTOTYPE, throwaway. The ten scenarios of the pocket sketch. Exits 0 only if all ten pass."""

import sys
from collections.abc import Callable

SCENARIOS: list[Callable[[], None]] = []


def main() -> int:
    for number, scenario in enumerate(SCENARIOS, start=1):
        scenario()
        print(f"{number:2} passed: {scenario.__doc__}")
    print(f"{len(SCENARIOS)} of 10 scenarios passed")
    return 0 if len(SCENARIOS) == 10 else 1


if __name__ == "__main__":
    sys.exit(main())
