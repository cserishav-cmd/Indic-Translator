import re
from src import translator

def test_extended_math_and_symbols(monkeypatch):
    def fake_translate(text, target):
        return text.replace('Example', 'उदाहरण')

    from src.sarvam_service import sarvam_service
    monkeypatch.setattr(sarvam_service, 'translate_text', fake_translate)

    elements = [
        {"text": "Inline math with parentheses: $f(x)=\alpha x + \beta$ and Example", "is_heading": False},
        {"text": "Display math with brackets: \\[ E = mc^2 \\] then Example", "is_heading": False},
        {"text": "Equation environment: \\begin{equation}a^2+b^2=c^2\\end{equation} Example", "is_heading": False},
        {"text": "Symbols: α β ≤ ≥ ± Example", "is_heading": False},
    ]

    translated = translator.translate_elements(elements, target_lang='hindi')

    assert len(translated) == 4
    assert '$f(x)=\alpha x + \beta$' in translated[0]['text']
    assert '\\[ E = mc^2 \\]' in translated[1]['text']
    assert '\\begin{equation}a^2+b^2=c^2\\end{equation}' in translated[2]['text']

    assert 'α' in translated[3]['text']
    assert 'β' in translated[3]['text']
    assert '≤' in translated[3]['text']
    assert '≥' in translated[3]['text']
    assert '±' in translated[3]['text']

    assert 'उदाहरण' in translated[0]['text']
    assert 'उदाहरण' in translated[1]['text']