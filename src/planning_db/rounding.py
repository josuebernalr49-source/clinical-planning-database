"""Rounding that gives the same result on every computer."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

GUARD_DIGITS = 6


def steady_round(values: ArrayLike, digits: int) -> NDArray[np.float64] | np.float64:
    """Round twice: first far beyond ``digits``, then to ``digits``.

    The last bits of a power or of a convolution depend on the processor and on its math library.
    When the exact value is a tie such as 7.875, those bits would decide its side. The first
    rounding removes them.
    """
    return np.round(np.round(values, digits + GUARD_DIGITS), digits)
