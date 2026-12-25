import unittest

from kitdev.core.addon_notices import deployment_lines, sync_notice


class AddonNoticeTests(unittest.TestCase):
    def test_deploy_report_includes_runtime_signature_results(self):
        lines = deployment_lines({"paste": {"version": "1.0.0", "sha256": "a" * 64}}, {"quote"}, True)
        self.assertIn("1 verificados · 1 bloqueados", lines[0])
        self.assertIn("paste v1.0.0", lines[1])
        self.assertIn("quote", lines[2])

    def test_deploy_empty_is_pending_not_verified(self):
        lines = deployment_lines({}, set(), True)
        self.assertIn("0 verificados", lines[0])
        self.assertIn("Pendiente", lines[1])

    def test_sync_report_escapes_and_bounds_untrusted_names(self):
        items = [("<b>untrusted</b>", "skip", ("name", "<secret>"))] * 20
        text, rich = sync_notice(items, {})
        self.assertIn("&lt;b&gt;untrusted&lt;/b&gt;", text)
        self.assertNotIn("<secret>", text)
        self.assertIn("8 resultado(s) más", text)
        self.assertEqual(rich.count("<tr>"), 13)

    def test_deploy_english(self):
        self.assertIn("0 verified", deployment_lines({}, set(), False, english=True)[0])


if __name__ == "__main__":
    unittest.main()
