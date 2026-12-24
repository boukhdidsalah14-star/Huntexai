import unittest
from decimal import Decimal

from app.fee_ledger import calculate_execution_fee, fee_status, native_fee_atomic, FEE_RATE_BPS


class ExecutionFeeTests(unittest.TestCase):
    def test_fee_rate_is_one_percent(self):
        self.assertEqual(FEE_RATE_BPS, 100)
        base, fee = calculate_execution_fee("100")
        self.assertEqual(base, Decimal("100.00000000"))
        self.assertEqual(fee, Decimal("1.00000000"))

    def test_buy_and_sell_each_calculate_separate_fee(self):
        _, buy_fee = calculate_execution_fee("25.50")
        _, sell_fee = calculate_execution_fee("30.00")
        self.assertEqual(buy_fee, Decimal("0.25500000"))
        self.assertEqual(sell_fee, Decimal("0.30000000"))

    def test_rejects_invalid_and_non_positive_values(self):
        for value in (None, "not-a-number", "NaN", "Infinity", "0", "-1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    calculate_execution_fee(value)

    def test_rounds_with_fixed_point_decimal_arithmetic(self):
        _, fee = calculate_execution_fee("0.12345678")
        self.assertEqual(fee, Decimal("0.00123457"))

    def test_native_fee_uses_exact_one_percent_atomic_rounding(self):
        self.assertEqual(native_fee_atomic(10_000_000_001), 100_000_000)
        self.assertEqual(fee_status(100_000_000, 10_000_000_001), "COLLECTED")
        self.assertEqual(fee_status(99_000_000, 10_000_000_001), "COLLECTED_RATE_MISMATCH")
        self.assertEqual(fee_status(101_000_000, 10_000_000_001), "COLLECTED_RATE_MISMATCH")
        self.assertEqual(fee_status(0, 10_000_000_001), "NOT_COLLECTED")


if __name__ == "__main__":
    unittest.main()
