"""Static guard for the compile-only MQL5 scaffold; not a MetaEditor test."""
from pathlib import Path
import re
import unittest

SOURCE = Path(__file__).resolve().parents[2] / "Experts" / "TickframeFoundation.mq5"


class CompileOnlyFoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_source_exists_and_declares_strict_mql5(self):
        self.assertIn('#property strict', self.source)
        self.assertIn('int OnInit()', self.source)

    def test_init_refuses_to_load(self):
        init = re.search(r"int\s+OnInit\s*\(\s*\)\s*\{(.*?)\n\s*\}", self.source, re.S)
        self.assertIsNotNone(init)
        self.assertIn("return(INIT_FAILED);", init.group(1))

    def test_no_order_or_position_mutation_apis(self):
        forbidden = (
            r"\bCTrade\b", r"\bOrderSend\s*\(", r"\bOrderSendAsync\s*\(",
            r"\bPositionOpen\s*\(", r"\bPositionClose\s*\(",
            r"\bPositionModify\s*\(", r"\bOrderDelete\s*\(",
            r"\bOrderModify\s*\(", r"\bTRADE_ACTION_",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.source))

    def test_no_terminal_account_quote_or_network_collection(self):
        forbidden = (
            r"\bAccountInfo", r"\bAccountInfoInteger", r"\bAccountInfoDouble",
            r"\bSymbolInfo", r"\bCopyTicks", r"\bCopyRates", r"\bWebRequest\s*\(",
            r"\bPositionsTotal\s*\(", r"\bHistorySelect\s*\(",
        )
        for pattern in forbidden:
            with self.subTest(pattern=pattern):
                self.assertIsNone(re.search(pattern, self.source))

    def test_tick_handler_is_empty(self):
        tick = re.search(r"void\s+OnTick\s*\(\s*\)\s*\{(.*?)\n\s*\}", self.source, re.S)
        self.assertIsNotNone(tick)
        self.assertFalse(tick.group(1).strip())


if __name__ == "__main__":
    unittest.main()

