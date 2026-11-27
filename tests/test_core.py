import json
import unittest

from databridge.core import (
    DataError,
    parse_csv,
    parse_json,
    render_csv,
    render_json,
    render_markdown,
    select,
    summarize,
)


class TableTests(unittest.TestCase):
    def test_multiline_csv_and_unicode(self):
        table = parse_csv('name,note\r\n"مريم","a,b\nline"\r\n')
        self.assertEqual(table.rows, (("مريم", "a,b\nline"),))
        self.assertEqual(parse_csv(render_csv(table)), table)
        self.assertEqual(json.loads(render_json(table))[0]["name"], "مريم")

    def test_json_types_and_order(self):
        table = parse_json('[{"x":1,"y":true},{"y":null,"x":2.5}]')
        self.assertEqual(table.rows, ((1, True), (2.5, None)))
        result = summarize(table)
        self.assertEqual(result["fields"][1]["missing"], 1)
        self.assertEqual(result["fields"][1]["types"], {"boolean": 1, "null": 1})
        self.assertEqual(select(table, ["y", "x"]).rows[0], (True, 1))

    def test_bad_shape_and_scalars(self):
        for raw in (
            "[]",
            '[{"a":1},{"b":2}]',
            '[{"a":1,"a":2}]',
            '[{"a":NaN}]',
            '[{"a":1e999}]',
            '[{"a":[]}]',
            "[1]",
        ):
            with self.subTest(raw=raw), self.assertRaises(DataError):
                parse_json(raw)
        for raw in ("", "a,a\nx,y", "a,b\nx", 'a\n"bad', "a,\n1,2"):
            with self.subTest(raw=raw), self.assertRaises(DataError):
                parse_csv(raw)
        with self.assertRaises(DataError):
            select(parse_csv("x\n1"), ["unknown"])

    def test_markdown_escapes_content(self):
        table = parse_csv('x,y\n"<script>","a|b"')
        rendered = render_markdown(table)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertIn(r"a\|b", rendered)
        self.assertNotIn("<script>", rendered)

    def test_invalid_delimiter_and_unicode(self):
        table = parse_csv("a\n1")
        for delimiter in ('"', "\n", "", "ab", chr(0xD800)):
            with self.subTest(delimiter=repr(delimiter)), self.assertRaises(DataError):
                parse_csv("a\n1", delimiter)
            with self.assertRaises(DataError):
                render_csv(table, delimiter)
        with self.assertRaises(DataError):
            parse_json('[{"a":"\\ud800"}]')
        with self.assertRaises(DataError):
            parse_json('[{"a":' + "9" * 5000 + "}]")

    def test_direct_input_bound(self):
        with self.assertRaises(DataError):
            parse_csv("x" * (16 * 1024 * 1024 + 1))

    def test_custom_delimiter_and_header_only(self):
        table = parse_csv("a;b\n1;2", ";")
        self.assertEqual(table.rows, (("1", "2"),))
        self.assertEqual(parse_csv("a,b\n").rows, ())
        self.assertEqual(summarize(parse_csv("a,b\n"))["rows"], 0)


if __name__ == "__main__":
    unittest.main()
