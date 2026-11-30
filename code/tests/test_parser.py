"""Unit tests for the incremental parser and the commit gate:  python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / "data" / "ps1-anticipatory-commerce"))

from agentx.gate import CommitGate  # noqa: E402
from agentx.lexicon import Lexicon, default_catalogue_path  # noqa: E402
from agentx.parser import parse  # noqa: E402

LEX = Lexicon(default_catalogue_path())


def P(text, final=True):
    return parse(text.split(), LEX, final=final)


class ParserTests(unittest.TestCase):
    def test_plain(self):
        f = P("I'm looking for black Pacevo running shoes size nine under four thousand please").fields
        self.assertEqual(f, {"category": "running shoes", "colour": "black", "size": "9",
                             "brand": "Pacevo", "max_price": 4000})

    def test_mid_correction(self):
        f = P("show me maroon size M, oops, XS Tanaro kurta max 1500 for a wedding").fields
        self.assertEqual(f["size"], "XS")

    def test_bare_corrected_number(self):
        self.assertEqual(P("get me olive size eight actually six slides from Urbanyx").fields["size"], "6")

    def test_number_words(self):
        self.assertEqual(P("tee within forty five hundred, size L").fields["max_price"], 4500)
        self.assertEqual(P("tee below one thousand five hundred").fields["max_price"], 1500)
        self.assertEqual(P("tee up to 0.8k").fields["max_price"], 800)

    def test_hinglish(self):
        f = P("mujhe like kaala Urbanyx jacket budget saadhe teen hazaar, M size milega?").fields
        self.assertEqual((f["colour"], f["max_price"], f["size"]), ("black", 3500, "M"))
        self.assertEqual(P("mujhe Pacevo navy casual sneakers das number hai kya?").fields["size"], "10")
        self.assertEqual(P("grey Zentrail joggers satrah sau ke andar").fields["max_price"], 1700)
        self.assertEqual(P("Pacevo tee do hazaar paanch sau tak").fields["max_price"], 2500)

    def test_open_tail(self):
        self.assertTrue(P("black running", final=False).open_tail)
        r = P("Loomsy dress under twenty", final=False)
        self.assertTrue(r.price_open)
        self.assertIsNone(r.fields["max_price"])

    def test_no_more_than_is_price_not_correction(self):
        r = P("slides no more than 700")
        self.assertEqual(r.fields["max_price"], 700)
        self.assertEqual(r.corrections, [])


class FormatTests(unittest.TestCase):
    """Number formats and spellings that do not appear in dev.jsonl."""

    def price(self, text):
        return P("Pacevo tee " + text).fields["max_price"]

    def test_price_formats(self):
        for text, want in [("under 4k", 4000), ("under 4 k", 4000), ("under four thousand", 4000),
                           ("₹3,999 max", 3999), ("under 4000 rupees", 4000), ("rs4000", 4000),
                           ("Rs.4000", 4000), ("INR 2500", 2500), ("budget 4000/-", 4000),
                           ("forty-five hundred", 4500), ("four and a half thousand", 4500),
                           ("two thousand and five hundred", 2500), ("4.5 thousand", 4500),
                           ("3 grand", 3000), ("not exceeding 1,200", 1200)]:
            self.assertEqual(self.price(text), want, text)

    def test_size_formats(self):
        for text, want in [("Pacevo sneakers UK9", "9"), ("Pacevo sneakers size-9", "9"),
                           ("Pacevo sneakers sz 9", "9"), ("Pacevo sneakers 9uk", "9"),
                           ("Tanaro jeans W32", "32"), ("Tanaro jeans 32 inch waist", "32"),
                           ("Loomsy tee x-large", "XL"), ("Loomsy tee 2 XL", "XXL"),
                           ("Loomsy tee extra-small", "XS"), ("Kudova sneakers size 8, max 2k", "8"),
                           ("Kudova sneakers uk size 10 rs 1000", "10")]:
            self.assertEqual(P(text).fields["size"], want, text)

    def test_hyphens_and_possessives(self):
        f = P("navy-blue Pacevo's t-shirt").fields
        self.assertEqual((f["colour"], f["brand"], f["category"]), ("navy", "Pacevo", "t-shirts"))
        self.assertEqual(P("Kesar-Loom kurta").fields["brand"], "Kesar Loom")

    def test_digit_then_word_is_two_numbers(self):
        r = P("not exceeding Rs.1149 one-piece medium Loomsy")
        self.assertEqual((r.fields["max_price"], r.fields["category"]), (1149, "dresses"))


class FuzzyTests(unittest.TestCase):
    def test_typos_are_fixed_and_soft(self):
        r = P("black Paceov sneekers size 9")
        self.assertEqual((r.fields["brand"], r.fields["category"]), ("Pacevo", "sneakers"))
        self.assertIn("brand", r.soft)
        self.assertEqual(P("Northwft blck jaket").fields["brand"], "Northweft")
        self.assertEqual(P("Northwft blck jaket").fields["colour"], "black")

    def test_common_words_are_never_corrected(self):
        r = P("can you find me coal black Pacevo sneakers, hold on")
        self.assertEqual(r.fields["category"], "sneakers")      # not headphones ("cans") or coat
        self.assertEqual(r.fields["colour"], "black")            # "hold" is not "gold"

    def test_abbreviations(self):
        self.assertEqual(P("Loomsy dress lrg").fields["size"], "L")
        self.assertEqual(P("Loomsy dress med").fields["size"], "M")


class CorrectionTests(unittest.TestCase):
    def test_negation(self):
        self.assertEqual(P("Pacevo sneakers size 9, wait, size 10 not 9").fields["size"], "10")
        self.assertEqual(P("Loomsy tee in black. actually red, not black").fields["colour"], "red")
        self.assertEqual(P("Loomsy tee not black, white").fields["colour"], "white")

    def test_multi_step(self):
        self.assertEqual(P("Loomsy tee black, no white, actually no, make it red").fields["colour"], "red")

    def test_pending_correction_tail(self):
        r = P("Loomsy red tee size M, make", final=False)
        self.assertTrue(r.pending_corr)
        self.assertTrue(P("Loomsy red tee size M, hmm", final=False).hesitation)

    def test_dangling_correction_retracts(self):
        r = P("Pacevo sneaker size 7 ash grey, wait no periwinkle")
        self.assertIsNone(r.fields["colour"])

    def test_value_not_stocked_is_repaired(self):
        r = P("green Urbanyx hoodie")          # hoodies come in olive, not green
        self.assertEqual(r.fields["colour"], "olive")
        self.assertIn("colour", r.soft)
        self.assertIsNone(P("Pacevo sandals size XL").fields["size"])

    def test_generic_and_prefix_category(self):
        self.assertEqual(P("black Pacevo shoes size 9").cat_group, ("running shoes", "sneakers"))
        r = P("grey hooded top Strydo")
        self.assertEqual(r.fields["category"], "hoodies")
        self.assertIn("category", r.soft)

    def test_generic_word_does_not_override_hard_size(self):
        r = P("jet black low top Pacevo UK 9")          # "top" alone would mean t-shirts/shirts
        self.assertEqual(r.fields["size"], "9")
        self.assertIsNone(r.cat_group)

    def test_colour_phrase_beats_category_word(self):
        f = P("Northweft casual shirt large, also it should be denim blue").fields
        self.assertEqual((f["category"], f["colour"]), ("shirts", "blue"))

    def test_common_modifier_does_not_guess_category(self):
        r = P("Strydo running footwear size 9 dark green for a party")
        self.assertNotEqual(r.fields["category"], "dresses")


class GateTests(unittest.TestCase):
    def feats(self, text, final=False):
        words = text.split()
        return CommitGate.features(parse(words, LEX, final=final), words, LEX)

    def test_comma_after_last_value_is_risky(self):
        g = CommitGate()
        risky = self.feats("Pacevo red tee size M under 900,")
        calm = self.feats("Pacevo red tee size M under 900 for my")
        self.assertGreater(g.p_wrong(risky), 5 * g.p_wrong(calm))

    def test_ev_needs_remaining_share(self):
        g = CommitGate()
        early = self.feats("show me red Pacevo tee")
        self.assertGreater(g.expected_value(early), g.margin)


class AgentTests(unittest.TestCase):
    def run_agent(self, text):
        from evaluate import Tools
        from agent import Agent
        tools = Tools()
        a = Agent(tools)
        a.start("t")
        commits = [o["commit"] for w in text.split() for o in [a.observe(w)] if o.get("commit")]
        return commits, a.finish(), tools.searches

    def test_plain_request_commits_once_with_one_search(self):
        commits, final, searches = self.run_agent(
            "I'm looking for black Pacevo running shoes size nine under four thousand please")
        self.assertEqual(final, "P0063")
        self.assertEqual(commits, ["P0063"])
        self.assertEqual(searches, 1)

    def test_no_commit_right_after_a_joiner(self):
        from evaluate import Tools
        from agent import Agent
        a = Agent(Tools())
        a.start("t")
        outs = [a.observe(w) for w in "mujhe chahiye basic tee burgundy M uh Loomsy. oh".split()]
        self.assertNotIn("commit", outs[-1])

    def test_no_commit_on_a_guessed_category(self):
        commits, _, _ = self.run_agent("I'd love ash grey hooded top large size no more than 3399 Loomsy label")
        self.assertEqual(commits, [])


class BackendTests(unittest.TestCase):
    def test_external_search_off_without_keys_and_falls_back(self):
        import os
        from evaluate import Tools
        from agentx.backends import FallbackBackend, LocalBackend, RezolveBackend, make_backend
        old = {k: os.environ.pop(k, None) for k in ("REZOLVE_API_KEY", "REZOLVE_KB_ID")}
        os.environ["AGENTX_SEARCH"] = "rezolve"
        try:
            self.assertEqual(make_backend(Tools()).name, "local")
        finally:
            os.environ.pop("AGENTX_SEARCH")
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v

        class Broken:
            def search(self, **kw):
                raise OSError("no network")
        tools = Tools()
        hits, complete = FallbackBackend(Broken(), LocalBackend(tools)).search(
            filters={"category": "caps"}, k=150)
        self.assertTrue(complete and hits and all(h["category"] == "caps" for h in hits))
        row = RezolveBackend._row({"id": "P0001", "metadata": {"price": "5599", "colour": "green"}})
        self.assertEqual((row["product_id"], row["price"], row["colour"]), ("P0001", 5599, "green"))


if __name__ == "__main__":
    unittest.main()
