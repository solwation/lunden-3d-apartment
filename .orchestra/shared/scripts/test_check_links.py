"""Regression checks for the repository's lightweight Markdown link checker."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("check-links.py")
SPEC = importlib.util.spec_from_file_location("check_links", SCRIPT)
check_links = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_links)


class TemplateTests(unittest.TestCase):
    def test_policy_template_links_survive_being_copied(self):
        # INSTALL.md copies it to .orchestra/project.md, where root-relative links break
        _, links = check_links.scan(SCRIPT.parent.parent / "PROJECT.example.md")
        self.assertEqual([link for link in links
                          if not link[1].startswith(("#", "https://"))], [])


class ScanTests(unittest.TestCase):
    def scan(self, markdown):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "document.md"
            path.write_text(markdown, encoding="utf-8")
            return check_links.scan(path)

    def test_shorter_fences_stay_inside_outer_block(self):
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                anchors, links = self.scan(
                    f"{marker * 4}markdown\n{marker * 3}\n"
                    "# Hidden\n[example](missing.md)\n"
                    f"{marker * 3}\n{marker * 4}\n"
                    "# Visible\n[real](README.md)\n"
                )
                self.assertEqual(anchors, {"visible"})
                self.assertEqual(links, [(8, "README.md")])

    def test_fence_with_info_text_does_not_close_block(self):
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                _, links = self.scan(
                    f"{marker * 3}markdown\n{marker * 3}python\n"
                    "[example](missing.md)\n"
                    f"{marker * 3}\n[real](README.md)\n"
                )
                self.assertEqual(links, [(5, "README.md")])

    def test_other_marker_cannot_close_block(self):
        for opener, other in (("```", "~~~"), ("~~~", "```")):
            with self.subTest(opener=opener):
                _, links = self.scan(
                    f"{opener}\n{other}\n[example](missing.md)\n"
                    f"{opener}\n[real](README.md)\n"
                )
                self.assertEqual(links, [(5, "README.md")])

    def test_longer_indented_closer_allows_trailing_whitespace(self):
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                _, links = self.scan(
                    f"  {marker * 3}markdown\n[example](missing.md)\n"
                    f"   {marker * 5} \t\n[real](README.md)\n"
                )
                self.assertEqual(links, [(4, "README.md")])

    def test_unclosed_fence_hides_rest_of_document(self):
        self.assertEqual(self.scan("```\n# Hidden\n[example](missing.md)\n"),
                         (set(), []))

    def test_backtick_in_info_text_is_not_an_opening_fence(self):
        _, links = self.scan("```invalid`info\n[real](README.md)\n")
        self.assertEqual(links, [(2, "README.md")])

    def test_wrapped_text_does_not_join_across_paragraphs(self):
        _, links = self.scan("[open\n\nclosed](missing.md)\n- [a](README.md)\n")
        self.assertEqual(links, [(4, "README.md")])

    def test_code_span_wrapping_lines_hides_only_its_own_text(self):
        _, links = self.scan(
            "Run `git\nstatus [code](ignored.md)` then see [the guide](missing.md) and `x`.\n"
        )
        self.assertEqual(links, [(2, "missing.md")])

    def test_linked_image_checks_image_and_outer_target(self):
        _, links = self.scan("A [![badge](icon.svg)](missing.md) b.\n"
                             "[![wrapped\nalt](img.png)](\nother.md)\n")
        self.assertEqual(links, [(1, "icon.svg"), (1, "missing.md"),
                                 (3, "img.png"), (4, "other.md")])

    def test_link_text_with_balanced_brackets(self):
        _, links = self.scan("See [the [x] guide](missing.md) and [\\[y](README.md).\n")
        self.assertEqual(links, [(1, "missing.md"), (1, "README.md")])

    def test_stray_bracket_does_not_swallow_later_link(self):
        _, links = self.scan("A [stray one, then [b](missing.md) and `[c](code.md)`.\n")
        self.assertEqual(links, [(1, "missing.md")])

    def test_angle_bracket_destination_with_spaces(self):
        _, links = self.scan('A [x](<my file.md>) b [y](<a b.md> "title").\n\n'
                             "[r]: <ref file.md> 'title'\n")
        self.assertEqual(links, [(1, "my file.md"), (1, "a b.md"), (3, "ref file.md")])

    def test_destination_with_balanced_parentheses(self):
        _, links = self.scan("A [p](a(b).md) q [q](c.md (title)) [![i](o(1).png)](d.md).\n")
        self.assertEqual(links, [(1, "a(b).md"), (1, "c.md"), (1, "o(1).png"), (1, "d.md")])

    def test_heading_collision_with_generated_suffix(self):
        anchors, _ = self.scan("# Foo\n# Foo\n# Foo-1\n# Foo\n")
        self.assertEqual(anchors, {"foo", "foo-1", "foo-1-1", "foo-2"})

    def test_heading_suffix_skips_existing_explicit_heading(self):
        anchors, _ = self.scan("# Foo\n# Foo-1\n# Foo\n# Foo\n")
        self.assertEqual(anchors, {"foo", "foo-1", "foo-2", "foo-3"})

    def test_heading_slug_preserves_inline_code_text(self):
        anchors, _ = self.scan(
            "## Avoid raw `<img>` tags\n"
            "## Replace `<release>`\n"
            "## Syntax `[alt](url)`\n"
            "## Code `_literal_` and `` `quoted` ``\n"
            "## Real <span>tag</span>\n"
        )
        self.assertEqual(anchors, {
            "avoid-raw-img-tags",
            "replace-release",
            "syntax-alturl",
            "code-_literal_-and-quoted",
            "real-tag",
        })

    def test_heading_slug_with_complex_links_and_underscore_emphasis(self):
        anchors, links = self.scan(
            "## Helper [foo](a(1).md) guide\n"
            "## Linked [a [b]](<my file.md>) and [![alt](i.png)](t.md)\n"
            "## See [`INSTALL.md`](INSTALL.md)\n"
            "## Check _this_ and __that__ and ___both___ and foo_bar\n"
            "## Single _ underscore\n"
        )
        self.assertEqual(anchors, {
            "helper-foo-guide",
            "linked-a-b-and-alt",
            "see-installmd",
            "check-this-and-that-and-both-and-foo_bar",
            "single-_-underscore",
        })
        self.assertEqual(links, [
            (1, "a(1).md"),
            (2, "my file.md"),
            (2, "i.png"),
            (2, "t.md"),
            (3, "INSTALL.md"),
        ])

    def test_indented_fences_in_list_items_hide_headings_and_links(self):
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                fence = marker * 3
                anchors, links = self.scan(
                    f"1. First step:\n\n    {fence}markdown\n    # Hidden\n\n"
                    f"    [example](missing.md)\n    {fence}\n\n"
                    f"- Outer item\n  - Nested item\n\n      {fence}markdown\n"
                    f"      # Hidden Nested\n      [example2](missing.md)\n"
                    f"      {fence}\n\n# Visible\n[real](README.md)\n"
                )
                self.assertEqual(anchors, {"visible"})
                self.assertEqual(links, [(18, "README.md")])

    def test_top_level_four_space_fence_is_not_treated_as_list_fence(self):
        anchors, links = self.scan(
            "Intro\n\n    ```\n    code\n\n# Visible\n[real](README.md)\n"
        )
        self.assertEqual(anchors, {"visible"})
        self.assertEqual(links, [(7, "README.md")])

    def test_blockquote_fences_hide_headings_and_links(self):
        for marker in ("`", "~"):
            with self.subTest(marker=marker):
                fence = marker * 3
                anchors, links = self.scan(
                    f"> [!NOTE]\n> {fence}markdown\n> # Hidden\n>\n"
                    f"> > {fence}\n> [example](missing.md)\n> {fence}\n"
                    f"> # Visible\n> [real](README.md)\n"
                )
                self.assertEqual(anchors, {"visible"})
                self.assertEqual(links, [(9, "README.md")])

    def test_blockquote_fence_closes_when_blockquote_ends(self):
        for separator in ("\n", ""):
            with self.subTest(separator=repr(separator)):
                anchors, links = self.scan(
                    "> ```markdown\n> # Hidden\n> [ignored](missing.md)\n"
                    f"{separator}# Visible\n[real](README.md)\n"
                )
                expected_line = 6 if separator else 5
                self.assertEqual(anchors, {"visible"})
                self.assertEqual(links, [(expected_line, "README.md")])

    def test_nested_blockquote_fence_closes_when_inner_quote_ends(self):
        anchors, links = self.scan(
            "> > ```markdown\n> > # Hidden\n> > [ignored](missing.md)\n"
            "> # Visible\n> [real](README.md)\n"
        )
        self.assertEqual(anchors, {"visible"})
        self.assertEqual(links, [(5, "README.md")])

    def test_nested_and_info_string_rules_in_list_and_blockquote_fences(self):
        anchors, links = self.scan(
            "1. Nested fence in list:\n"
            "    ````markdown\n    ```\n    # Hidden\n    [ignored](missing.md)\n"
            "    ```\n    ````\n    [real1](one.md)\n"
            "2. Invalid info string in list:\n"
            "    ```invalid`info\n    [real2](two.md)\n"
            "> ```markdown\n> ```python\n> [ignored2](missing.md)\n> ```\n"
            "> [real3](three.md)\n"
        )
        self.assertEqual(anchors, set())
        self.assertEqual(links, [(8, "one.md"), (11, "two.md"), (16, "three.md")])

    def test_combined_list_and_blockquote_fences(self):
        anchors, links = self.scan(
            "> 1. Quoted list:\n>\n>     ```markdown\n>     # Hidden\n"
            ">     [ignored1](missing.md)\n>     ```\n> [real1](one.md)\n\n"
            "1. List with quote:\n\n    > ```markdown\n    > # Hidden2\n"
            "    > [ignored2](missing.md)\n    > ```\n\n    [real2](two.md)\n"
        )
        self.assertEqual(anchors, set())
        self.assertEqual(links, [(7, "one.md"), (16, "two.md")])

    def test_wrapped_links_in_list_items_and_blockquotes(self):
        _, links = self.scan(
            "- Bullet with [wrapped\n  text](one.md) and [target\n"
            "  wraps](\n  two.md).\n"
            "1. Numbered [lazy\nwrap](three.md).\n\n"
            "> See [guide](\n> four.md) and [wrapped\n> text](five.md).\n"
            "> Run `git\n> status [x](ignored.md)` then [real](\n> six.md).\n"
        )
        self.assertEqual(links, [
            (2, "one.md"),
            (4, "two.md"),
            (6, "three.md"),
            (9, "four.md"),
            (10, "five.md"),
            (13, "six.md"),
        ])


class CommandTests(unittest.TestCase):
    def run_checker(self, markdown):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text(markdown, encoding="utf-8")
            subprocess.run(["git", "init", "-q", directory], check=True)
            subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], cwd=root,
                                  capture_output=True, text=True)

    def test_nested_examples_and_collision_anchor_pass(self):
        result = self.run_checker(
            "````markdown\n```\n[example](missing.md)\n```\n````\n"
            "# Foo\n# Foo\n# Foo-1\n# Foo\n[real](#foo-1-1)\n"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK: 1 relative links checked", result.stdout)

    def test_broken_link_after_info_text_is_reported(self):
        result = self.run_checker(
            "```markdown\n```python\n[example](ignored.md)\n```\n"
            "[real](missing.md)\n"
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("README.md:5: missing file: missing.md", result.stdout)
        self.assertNotIn("ignored.md", result.stdout)

    def test_broken_link_with_wrapped_text_is_reported(self):
        result = self.run_checker(
            "Intro `[code](ignored.md)` and [text that\nwraps](missing.md) here.\n"
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("README.md:2: missing file: missing.md", result.stdout)
        self.assertNotIn("ignored.md", result.stdout)

    def test_list_and_blockquote_fences_pass_and_wrapped_blockquote_link_reported(self):
        ok_result = self.run_checker(
            "1. Step:\n\n    ```markdown\n    # Hidden\n\n    [ignored](missing.md)\n"
            "    ```\n\n> ```markdown\n> # Hidden2\n>\n> [ignored2](missing.md)\n"
            "> ```\n\n> See [self](\n> README.md)\n"
        )
        self.assertEqual(ok_result.returncode, 0, ok_result.stdout + ok_result.stderr)
        self.assertIn("OK: 1 relative links checked", ok_result.stdout)

        fail_result = self.run_checker(
            "> ```markdown\n> [ignored](ignored.md)\n> ```\n"
            "> See [guide](\n> missing.md)\n"
        )
        self.assertEqual(fail_result.returncode, 1, fail_result.stdout + fail_result.stderr)
        self.assertIn("README.md:5: missing file: missing.md", fail_result.stdout)
        self.assertNotIn("ignored.md", fail_result.stdout)

    def test_explicit_html_anchor_is_a_target_outside_code(self):
        ok_result = self.run_checker(
            '- <a id="Own-Anchor"></a>**A bullet.** Text.\n\n<a class="x" name=\'second\'></a>\n\n'
            "See [one](#own-anchor) and [two](#second).\n"
        )
        self.assertEqual(ok_result.returncode, 0, ok_result.stdout + ok_result.stderr)
        self.assertIn("OK: 2 relative links checked", ok_result.stdout)

        fail_result = self.run_checker(
            'Write `<a id="shown"></a>` there.\n\n```\n<a id="fenced"></a>\n```\n\n'
            "[code](#shown) [fence](#fenced)\n"
        )
        self.assertEqual(fail_result.returncode, 1, fail_result.stdout + fail_result.stderr)
        self.assertIn("missing anchor: #shown", fail_result.stdout)
        self.assertIn("missing anchor: #fenced", fail_result.stdout)


if __name__ == "__main__":
    unittest.main()
