#!/usr/bin/env python3
"""Keep the public A/B model names consistent across the two phone figures.

Model A = customer AND seller run fips (the customer is a mesh peer).
Model B = only the seller runs fips (the customer is carried / keyless).
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def flat(text):
    """Collapse hard-wrapped prose so assertions survive line breaks."""
    return re.sub(r"\s+", " ", text)


class PhoneModelNaming(unittest.TestCase):
    def text(self, filename):
        return (ROOT / filename).read_text(encoding="utf-8")

    def test_models_figure(self):
        text = self.text("assets/phone-models-a-b.svg")
        self.assertIn("MODEL A · every customer runs fips2go — a real mesh peer", text)
        self.assertIn(
            "MODEL B · only the seller's phone runs fips — customers carried", text
        )

    def test_bypass_figure(self):
        text = self.text("assets/phone-bypass.svg")
        self.assertIn("A · PEER MODEL — customers and seller are both fips nodes", text)
        self.assertIn(
            "B · GATEWAY MODEL — only the seller runs fips, customers carried", text
        )

    def test_article(self):
        text = flat(self.text("phone-as-tollgate.md"))
        self.assertIn("### Model A — every customer is a peer", text)
        self.assertIn("### Model B — the customer is carried", text)
        self.assertIn(
            "Model A, the peer model, where customer and seller are both fips nodes",
            text,
        )
        self.assertIn("Model B, the gateway model, where only the seller runs fips", text)

    def test_no_inverted_wording(self):
        """The inversion this guard exists for: A described as seller-only."""
        for name in ("assets/phone-models-a-b.svg", "assets/phone-bypass.svg"):
            text = self.text(name)
            self.assertNotIn(
                "MODEL A · only the seller", text, f"{name} describes A as seller-only"
            )
            self.assertNotIn(
                "A · GATEWAY MODEL", text, f"{name} labels A as the gateway model"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
