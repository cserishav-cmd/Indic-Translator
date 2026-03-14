import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

def translate_idiomatic(text: str, target_lang: str, source_lang: str = "Auto-Detect") -> dict:
    """
    Translates text idiomatically using Gemini 2.5 Flash, following the expert
    idiom/phrase translation prompt.
    Returns a dict with 'translated_text' and optional 'deep_analysis'.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing. Cannot perform idiomatic translation.")

    genai.configure(api_key=api_key)
    
    # We use gemini-2.5-flash since we need high nuance and formatting adherence
    model = genai.GenerativeModel('gemini-2.5-flash-lite')
    
    system_prompt = f"""You are an expert polyglot translation engine specializing in the 22 scheduled languages of India. Your task is to accurately translate text while preserving cultural nuances, idioms, and context.

CRITICAL RULES:
1. STRICT SCRIPT ENFORCEMENT: You MUST output the translation using the correct, natural script for the {target_lang.upper()} language. Absolutely DO NOT repeat the input text or use the source language's script unless both languages naturally share the exact same script (e.g., Hindi and Marathi).
2. NO PARROTING: You must translate the text. Do not output the source text.
3. IDIOMS & PHRASES: Do not translate idioms literally. Provide the equivalent cultural idiom in the target language or translate the true underlying meaning.

TRANSLATION TASK:
- Source Language: {source_lang}
- Target Language: {target_lang}

Return the result STRICTLY as a JSON object with this exact structure (no markdown wrapping, no extra conversational text). The translated text MUST be in the correct script for {target_lang}:
{{
    "translated_text": "The final idiomatic translation here in the correct target language script",
    "deep_analysis": {{
        "transliteration": "How the translation is pronounced (Latin script)",
        "tone": "The tone of the original text",
        "cultural_context": "Explanation of nuances or idioms adapted.",
        "alternatives": ["Alternative translation 1", "Alternative translation 2"]
    }}
}}
"""

    prompt = f"{system_prompt}\n\nInput Text to Translate:\n{text}"
    
    try:
        response = model.generate_content(prompt)
        # Parse JSON response
        response_text = response.text.strip()
        
        # Remove markdown JSON wrappers if Gemini still includes them
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
            
        import json
        result = json.loads(response_text.strip())
        return result
        
    except Exception as e:
        print(f"❌ Idiomatic translation failed: {e}")
        raise e
