import re
from src import translator

def test_math_placeholders_preserved(monkeypatch):
    def fake_translate(text, target):
        return text.replace('Hello', 'नमस्ते')

    from src.sarvam_service import sarvam_service
    monkeypatch.setattr(sarvam_service, 'translate_text', fake_translate)

    elements = [
        {"text": "Calculate $E=mc^2$ and Hello", "is_heading": False},
        {"text": "Display math: $$\int_0^1 x^2 dx$$ followed by Hello", "is_heading": False},
    ]

    translated = translator.translate_elements(elements, target_lang='hindi')

    assert len(translated) == 2
    assert '$E=mc^2$' in translated[0]['text']
    assert '$$\int_0^1 x^2 dx$$' in translated[1]['text']
    assert 'नमस्ते' in translated[0]['text']
    assert 'नमस्ते' in translated[1]['text']
