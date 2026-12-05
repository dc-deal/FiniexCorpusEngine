"""Presentation MathML → LaTeX (84.a): each case invented, each LaTeX rendered by KaTeX and held to the source's canonical
tokens, the round trip that decides whether a publisher's formula is served."""

import pytest

from backend.conversion.checks import katex_check
from backend.conversion.measurement import reader_scoring
from backend.ingestion.clean_sections import mathml_latex

M = '<math xmlns="http://www.w3.org/1998/Math/MathML">{}</math>'
CASES = {
    'a scripted base keeps no parentheses': (M.format('<msub><mover><mi>w</mi><mo>~</mo></mover><mi>i</mi></msub>'),
                                             '\\tilde{w}_i'),
    'a fraction with sub and superscripts': (M.format('<mfrac><mrow><mn>1</mn><mo>+</mo><msub><mi>r</mi><mi>S</mi></msub>'
                                                      '</mrow><msup><mi>b</mi><mo>′</mo></msup></mfrac>'),
                                            "\\frac{1+r_S}{b'}"),
    'a sum with limits and Greek': (M.format('<munderover><mo>∑</mo><mrow><mi>i</mi><mo>=</mo><mn>1</mn></mrow><mi>n</mi>'
                                             '</munderover><msub><mi>σ</mi><mi>i</mi></msub>'), '\\sum_{i=1}^n\\sigma_i'),
    'a root and a function name': (M.format('<msqrt><mi>ln</mi><mo>⁡</mo><mi>x</mi></msqrt>'), '\\sqrt{\\ln x}'),
    'a subscript that is a function': (M.format('<msub><mi>w</mi><mi>max</mi></msub>'), 'w_{\\max}'),
    'text and a percent': (M.format('<mtext>Return</mtext><mo>=</mo><mn>5</mn><mo>%</mo>'), '\\text{Return}=5\\%'),
    'a fenced pair': (M.format('<mfenced><mi>x</mi><mi>t</mi></mfenced>'), '(x,t)'),
    'a commented formula with a namespace prefix': ('<m:math><m:msup><m:mi>e</m:mi><m:mn>2</m:mn></m:msup></m:math>', 'e^2'),
    'an underbrace': (M.format('<munder><munder><mrow><mi>a</mi><mo>+</mo><mi>b</mi></mrow><mo>︸</mo></munder>'
                               '<mtext>sum</mtext></munder>'), '\\underbrace{a+b}_{\\text{sum}}'),
    'a table of two rows': (M.format('<mtable><mtr><mtd><mi>a</mi></mtd><mtd><mn>1</mn></mtd></mtr>'
                                     '<mtr><mtd><mi>b</mi></mtd><mtd><mn>2</mn></mtd></mtr></mtable>'),
                            '\\begin{array}{ll}a & 1 \\\\ b & 2\\end{array}'),
}


@pytest.mark.parametrize('name', sorted(CASES))
def test_a_formula_converts_and_survives_the_round_trip(name):
    mathml, expected = CASES[name]
    latex = mathml_latex.to_latex(mathml)
    assert latex == expected
    rendered = katex_check.check_many([(latex, True)])[0]
    assert rendered.ok, rendered.error
    assert reader_scoring.canonical_math(rendered.mathml) == reader_scoring.canonical_math(mathml)


def test_block_display_is_read_from_the_source():
    assert mathml_latex.is_block('<math display="block"><mi>x</mi></math>')
    assert mathml_latex.is_block("<m:math display='block'><m:mi>x</m:mi></m:math>")
    assert not mathml_latex.is_block('<math display="inline"><mi>x</mi></math>')
