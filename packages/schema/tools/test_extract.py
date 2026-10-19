#!/usr/bin/env python3
"""Tests for extract_capabilities.py. Run from the repo root:  python3 -I packages/schema/tools/test_extract.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract_capabilities as ex  # noqa: E402
import supplier_form as sf  # noqa: E402

Q = sf.template_questions()


def run(text, key="capabilities"):
    page = f"SOURCE: https://example.com/{key}\nFETCHED: 2026-10-18\n\n{text}"
    return {e["id"]: e for e in ex.extract({key: page}, Q)}


def norm(s):
    return ex.norm(s)


class Extraction(unittest.TestCase):
    def test_layers_range_and_up_to(self):
        r = run("We make PCBs from 1 to 12 layers including multilayer boards.")
        self.assertEqual(r["FAB-002"]["value"], 12)
        self.assertEqual(r["FAB-001"]["value"], 1)
        r = run("Our factory builds multilayer boards up to 24 layers.")
        self.assertEqual(r["FAB-002"]["value"], 24)

    def test_surface_finishes(self):
        r = run("Surface finish: HASL lead free, ENIG, OSP and immersion silver are available.")
        sel = r["FAB-055"]["selected"]
        for lab in ("HASL / lead-free", "ENIG (immersion gold)", "OSP", "Immersion silver"):
            self.assertIn(lab, sel)
        self.assertNotIn("HASL / leaded", sel)

    def test_plain_hasl_means_both_but_says_so_in_evidence(self):
        sel = run("Finishes: HASL and ENIG.")["FAB-055"]["selected"]
        self.assertIn("HASL / leaded", sel)
        self.assertIn("HASL / lead-free", sel)

    def test_materials(self):
        r = run("We offer aluminium core PCB, flexible PCB and Rogers high-frequency boards. We do not do ceramic.")
        sel = r["FAB-005"]["selected"]
        self.assertIn("Aluminium metal core PCB (MCPCB)", sel)
        self.assertIn("Polyimide flex PCB", sel)
        self.assertIn("Rogers / PTFE high-frequency laminates", sel)

    def test_copper_inner_vs_outer(self):
        r = run("Outer layer copper: 1 oz, 2 oz and 3 oz. Inner layer copper 0.5 oz or 1 oz.")
        self.assertEqual(r["FAB-020"]["selected"], ["1 oz", "2 oz", "3 oz"])
        self.assertEqual(r["FAB-021"]["selected"], ["0.5 oz", "1 oz"])
        self.assertEqual(r["FAB-022"]["value"], 3)

    def test_trace_space_mil_to_mm(self):
        r = run("Minimum trace width / spacing is 4/4 mil for 1 oz copper.")
        self.assertAlmostEqual(r["FAB-026"]["value"], 0.102, places=3)
        self.assertAlmostEqual(r["FAB-027"]["value"], 0.102, places=3)

    def test_mask_colours_need_mask_context(self):
        r = run("Solder mask colours: green, black, blue and red. Our logo is purple.")
        self.assertEqual(r["FAB-058"]["selected"], ["green", "black", "blue", "red"])

    def test_assembly_and_inspection(self):
        r = run("We offer SMT assembly, through-hole assembly and BGA assembly with X-ray, AOI and functional test. Turnkey and consignment supported.")
        self.assertIn("SMT single-sided", r["ASM-002"]["selected"])
        self.assertIn("Through-hole (THT) assembly", r["ASM-002"]["selected"])
        self.assertIn("BGA assembly", r["ASM-002"]["selected"])
        self.assertIn("2D X-ray inspection", r["QA-002"]["selected"])
        self.assertIn("Turnkey (you buy all components)", r["SRC-001"]["selected"])
        self.assertEqual(r["ASM-001"]["value"], "Yes")

    def test_certifications(self):
        r = run("ISO 9001:2015, ISO 14001 and IATF 16949 certified. RoHS compliant.")
        for lab in ("ISO 9001", "ISO 14001 (environment)", "IATF 16949 (automotive)", "RoHS compliant process"):
            self.assertIn(lab, r["CO-021"]["selected"])

    def test_year_established(self):
        self.assertEqual(run("The company was established in 1998 in Pune.", key="about")["CO-004"]["value"], 1998)

    def test_every_quote_is_verbatim_and_labels_are_form_labels(self):
        text = ("We manufacture PCBs up to 10 layers. Finishes: ENIG, OSP, HASL lead free. Solder mask colour: green and blue. "
                "SMT assembly with AOI and X-ray. Copper 1 oz and 2 oz. Min trace/space 5/5 mil. Established in 2005.")
        page = f"SOURCE: x\nFETCHED: y\n\n{text}"
        for e in ex.extract({"home": page}, Q):
            for ev in e["evidence"]:
                self.assertIn(norm(ev["quote"]), norm(page), ev)
            if "selected" in e:
                for lab in e["selected"]:
                    self.assertIn(lab, Q[e["id"]]["options"])
            self.assertEqual(e["basis"], "extracted")

    def test_blog_and_advice_are_ignored(self):
        blog = "SOURCE: https://example.com/blog/what-is-enig\nFETCHED: x\n\nWe offer ENIG and OSP finishes. Founded in 1991, Eurocircuits has grown."
        self.assertEqual(ex.extract({"blog-what-is-enig": blog}, Q), [])
        r = run("You should avoid placing 0.4 mm pitch fine-pitch ICs near the edge. Designers typically use 3-zone reflow.")
        self.assertNotIn("ASM-017", r)
        self.assertNotIn("ASM-028", r)

    def test_founding_year_only_from_home_or_about(self):
        self.assertNotIn("CO-004", run("Founded in 2001 by engineers.", key="products-pcb"))
        self.assertEqual(run("Founded in 2001 by engineers.", key="about-us")["CO-004"]["value"], 2001)

    def test_moq_needs_an_explicit_statement(self):
        self.assertNotIn("ASM-033", run("Every large-scale product begins as a single unit."))
        self.assertEqual(run("No MOQ for prototype assembly.")["ASM-033"]["value"], 1)

    def test_nothing_found_gives_nothing(self):
        self.assertEqual(ex.extract({"home": "SOURCE: x\nFETCHED: y\n\nWelcome to our site. Contact us today."}, Q), [])


if __name__ == "__main__":
    unittest.main()
