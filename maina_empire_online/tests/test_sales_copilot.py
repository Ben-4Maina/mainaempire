import unittest

from vanman_v2.sales_copilot import (
    MAX_PROMPT_CHARS,
    MAX_TRANSCRIPT_CHARS,
    build_copilot_prompt,
    tier_allows,
    validate_copilot_input,
)


class SalesCopilotTests(unittest.TestCase):
    def test_tier_access_is_cumulative_and_fails_closed(self):
        self.assertTrue(tier_allows("growth", "growth"))
        self.assertFalse(tier_allows("growth", "scale"))
        self.assertTrue(tier_allows("enterprise", "scale"))
        self.assertFalse(tier_allows("unknown", "growth"))

    def test_input_validation_limits_modes_and_lengths(self):
        self.assertEqual(validate_copilot_input("strategy", "Budget is the concern")["mode"], "strategy")
        with self.assertRaises(ValueError):
            validate_copilot_input("root", "hello")
        with self.assertRaises(ValueError):
            validate_copilot_input("objection", "Budget", "transcript")
        with self.assertRaises(ValueError):
            validate_copilot_input("roleplay", "Practice", "x" * (MAX_TRANSCRIPT_CHARS + 1))
        with self.assertRaises(ValueError):
            validate_copilot_input("strategy", "x" * (MAX_PROMPT_CHARS + 1))

    def test_prompt_uses_allowlisted_deal_fields_only(self):
        prompt = build_copilot_prompt("strategy", "Prepare a discovery call", {
            "title": "Renewal",
            "stage": "proposal",
            "value_kes": 45000,
            "company": "Example Ltd",
            "next_step": "Send scope",
            "next_step_due": "2026-12-20",
            "customer_email": "private@example.com",
            "api_key": "must-not-leak",
        })
        self.assertIn("Example Ltd", prompt)
        self.assertIn("45000.0", prompt)
        self.assertNotIn("private@example.com", prompt)
        self.assertNotIn("must-not-leak", prompt)
        self.assertIn("do not send messages", prompt.lower())

    def test_objection_mode_requires_ethical_value_led_coaching(self):
        prompt = build_copilot_prompt("objection", "They say it costs too much", {})
        self.assertIn("empathetic response", prompt)
        self.assertIn("fabricated scarcity", prompt)

    def test_roleplay_uses_only_user_supplied_transcript(self):
        prompt = build_copilot_prompt("roleplay", "Practise a discovery call", {}, "Buyer: What is included?")
        self.assertIn("Buyer: What is included?", prompt)
        self.assertIn("Do not infer emotions", prompt)

    def test_unknown_mode_fails_closed(self):
        with self.assertRaises(ValueError):
            build_copilot_prompt("autonomous", "Do it", {})


if __name__ == "__main__":
    unittest.main()
