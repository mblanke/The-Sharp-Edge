"""The one bound on an ingredient quantity.

`amount` was a bare `float`, which pydantic accepts as NaN or Infinity — and
`1e999` is *valid* RFC-8259 JSON, so a standards-compliant client could store one
without trying to. Nothing downstream survives it: `scaling.format_amount` raises
(taking `/scale`, `/formula`, `/repan` and both whole-notebook exports with it, so
one bad row hid every recipe), the Swift port *traps* on `Int(Double.nan)`, and the
TypeScript port renders `"0"` for a NaN cup measurement — a plausible-looking wrong
quantity, which is the worst of the three in a kitchen.

The gate is here so a bad value cannot be stored; `format_amount` guards again in
all three languages so a row stored before this existed cannot take an export down.

Negative is refused for the same reason it is never right: there is no such thing as
minus a cup of flour, and it renders as garbage rather than failing.
"""

from typing import Annotated

from pydantic import Field

# 1000 kg in grams. Larger than any household quantity and far from the range where
# float arithmetic on a 4x scale factor loses integers.
MAX_AMOUNT = 1_000_000.0

Amount = Annotated[float, Field(ge=0, le=MAX_AMOUNT, allow_inf_nan=False)]
