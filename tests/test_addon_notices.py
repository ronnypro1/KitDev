import unittest

from kitdev.core.addon_notices import deployment_lines, deployment_notice, sync_notice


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

    def test_deploy_complete_does_not_claim_pending(self):
        self.assertNotIn("Pendiente", "\n".join(deployment_lines({}, {"quote"}, True, sync_status="complete")))
        self.assertIn("resultados locales", "\n".join(deployment_lines({}, {"quote"}, True, sync_status="failed")))

    def test_sync_signature_reason_is_specific_but_bounded(self):
        text, rich = sync_notice([("quote", "skip", ("signature", "SHA-256 no coincide con el contenido")),
                                  ("paste", "skip", ("signature", "<secret>"))], {})
        self.assertIn("SHA-256 no coincide", text)
        self.assertIn("SHA-256 no coincide", rich)
        self.assertNotIn("<secret>", text)
        self.assertNotIn("<secret>", rich)

    def test_deploy_english(self):
        self.assertIn("0 verified", deployment_lines({}, set(), False, english=True)[0])

    def test_deployment_table_has_release_and_all_four_addons(self):
        names = ("fakeaction", "paste", "quote", "typewriter")
        addons = {name: {"version": "1.0.0"} for name in names}
        text, rich = deployment_notice(addons, set(), True, "a" * 40, sync_status="complete")
        self.assertIn("<table bordered compact>", rich)
        self.assertTrue(rich.startswith("<details open><summary>"))
        self.assertIn("4/4 addons</summary><table", rich)
        self.assertTrue(rich.endswith("</table></details>"))
        self.assertIn("<td>KitDev</td><td><code>" + "a" * 12 + "</code></td><td>✅ Válida</td>", rich)
        self.assertIn("<td>4 verificados</td><td>0 bloqueados</td>", rich)
        self.assertEqual(rich.count("<tr>"), 7)
        for name in names:
            self.assertIn(f"<td>{name}</td><td>v1.0.0</td><td>✅ Válida</td>", rich)
            self.assertIn(name + " v1.0.0", text)
        self.assertIn("4 verificados · 0 bloqueados", text)
        self.assertNotIn("Pendiente", rich)
        self.assertNotIn("a" * 40, rich)

    def test_deployment_table_distinguishes_blocked_and_unverified(self):
        text, rich = deployment_notice({}, {"quote"}, True, None, sync_status="failed")
        self.assertIn("<td>KitDev</td><td>—</td><td>⚠️ Sin verificar</td>", rich)
        self.assertIn("<td>quote</td><td>—</td><td>⏭ Bloqueado</td>", rich)
        self.assertIn("1 bloqueados", rich)
        self.assertIn("0/1 addons · ⚠️ 1 bloqueados · ⚠️ KitDev</summary>", rich)
        self.assertIn("resultados locales", rich)
        self.assertIn("resultados locales", text)
        self.assertNotIn("✅ Válida", rich)

    def test_deployment_table_escapes_and_bounds_rows_in_english(self):
        addons = {f"<a{i}>": {"version": "<v>"} for i in range(14)}
        blocked = {f"<b{i}>" for i in range(14)}
        text, rich = deployment_notice(addons, blocked, True, "b" * 40, english=True)
        self.assertEqual(rich.count("<tr>"), 27)
        self.assertTrue(rich.startswith("<details><summary>"))
        self.assertIn("14/28 addons · ⚠️ 14 blocked</summary>", rich)
        self.assertIn("14 verified", rich)
        self.assertIn("14 blocked", rich)
        self.assertIn("&lt;a0&gt;", rich)
        self.assertIn("&lt;v&gt;", rich)
        self.assertNotIn("<b0>", rich)
        self.assertIn("4 more in console.", rich)
        self.assertIn("Pending channel sync.", rich)
        self.assertIn("Pending channel sync.", text)

    def test_fifth_addon_closes_deployment_table_without_omitting_it(self):
        addons = {f"addon{i}": {"version": "1.0.0"} for i in range(5)}
        _, rich = deployment_notice(addons, set(), False, "a" * 40)
        self.assertTrue(rich.startswith("<details><summary>"))
        self.assertIn("<td>addon4</td><td>v1.0.0</td>", rich)
        self.assertEqual(rich.count("<tr>"), 8)

    def test_sync_table_disclosure_threshold(self):
        items = [(f"addon{i}", "skip", ("signature", "Firma inválida")) for i in range(7)]
        _, short = sync_notice(items[:6], {})
        _, long = sync_notice(items, {})
        self.assertTrue(short.startswith("<details open><summary>"))
        self.assertTrue(long.startswith("<details><summary>"))
        self.assertIn("0/7 · ⚠️ 7</summary>", long)
        self.assertIn("<td>addon6</td>", long)


if __name__ == "__main__":
    unittest.main()
