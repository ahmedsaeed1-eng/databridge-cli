import unittest
from hypothesis import given, settings, strategies as st
from databridge.core import Table, parse_csv, render_csv


class PropertyTests(unittest.TestCase):
    @settings(max_examples=75, database=None, deadline=None)
    @given(
        st.lists(
            st.tuples(
                st.text(alphabet='abc,;\n\r"م', max_size=40),
                st.text(alphabet='abc,;\n\r"م', max_size=40),
            ),
            max_size=10,
        ),
        st.sampled_from([",", ";", "\t"]),
    )
    def test_csv_preserves_quoted_cells(self, rows, delimiter):
        table = Table(("left", "right"), tuple(rows))
        self.assertEqual(parse_csv(render_csv(table, delimiter), delimiter), table)
