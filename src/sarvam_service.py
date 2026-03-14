import os
import requests
import json
from enum import Enum
from dotenv import load_dotenv

load_dotenv()

# Define supported languages and their codes
class SarvamLanguage(Enum):
    ASSAMESE = "as-IN"
    BENGALI = "bn-IN"
    BODO = "br-IN"
    DOGRI = "doi-IN"
    ENGLISH = "en-IN"
    GUJARATI = "gu-IN"
    HINDI = "hi-IN"
    KANNADA = "kn-IN"
    KASHMIRI = "ks-IN"
    KONKANI = "kok-IN"
    MAITHILI = "mai-IN"
    MALAYALAM = "ml-IN"
    MANIPURI = "mni-IN"
    MARATHI = "mr-IN"
    NEPALI = "ne-IN"
    ODIA = "or-IN"
    PUNJABI = "pa-IN"
    SANSKRIT = "sa-IN"
    SANTALI = "sat-IN"
    SINDHI = "sd-IN"
    TAMIL = "ta-IN"
    TELUGU = "te-IN"
    URDU = "ur-IN"

def get_sarvam_lang_code(lang_str: str) -> str:
    """Map common language names to Sarvam API codes."""
    mapping = {
        "assamese": SarvamLanguage.ASSAMESE.value,
        "bengali": SarvamLanguage.BENGALI.value,
        "bodo": SarvamLanguage.BODO.value,
        "dogri": SarvamLanguage.DOGRI.value,
        "english": SarvamLanguage.ENGLISH.value,
        "gujarati": SarvamLanguage.GUJARATI.value,
        "hindi": SarvamLanguage.HINDI.value,
        "kannada": SarvamLanguage.KANNADA.value,
        "kashmiri": SarvamLanguage.KASHMIRI.value,
        "konkani": SarvamLanguage.KONKANI.value,
        "maithili": SarvamLanguage.MAITHILI.value,
        "malayalam": SarvamLanguage.MALAYALAM.value,
        "manipuri": SarvamLanguage.MANIPURI.value,
        "marathi": SarvamLanguage.MARATHI.value,
        "nepali": SarvamLanguage.NEPALI.value,
        "odia": SarvamLanguage.ODIA.value,
        "punjabi": SarvamLanguage.PUNJABI.value,
        "sanskrit": SarvamLanguage.SANSKRIT.value,
        "santali": SarvamLanguage.SANTALI.value,
        "sindhi": SarvamLanguage.SINDHI.value,
        "tamil": SarvamLanguage.TAMIL.value,
        "telugu": SarvamLanguage.TELUGU.value,
        "urdu": SarvamLanguage.URDU.value,
    }
    return mapping.get(lang_str.lower(), SarvamLanguage.HINDI.value)

class SarvamService:
    def __init__(self):
        self.api_key = os.getenv("SARVAM_API_KEY")
        if not self.api_key:
             print("❌ ERROR: SARVAM_API_KEY environment variable not found.")
        self.base_url = "https://api.sarvam.ai"
        self.headers = {
            "api-subscription-key": self.api_key or "",
            "Content-Type": "application/json"
        }

    def translate_text(self, text: str, target_lang_name: str, source_lang_name: str = "english", include_transliteration: bool = True) -> str:
        """
        Translates text using Sarvam's /translate endpoint.
        Optionally transliterates it into Latin script (Banglish/Hinglish).
        """
        if not text.strip():
            return ""

        url = f"{self.base_url}/translate"
        
        target_code = get_sarvam_lang_code(target_lang_name)
        source_code = get_sarvam_lang_code(source_lang_name)

        payload = {
            "input": text,
            "source_language_code": source_code,
            "target_language_code": target_code
        }

        try:
            print(f"Sending translate payload: {payload}, headers: {self.headers}")
            response = requests.post(url, headers=self.headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            print(f"Sarvam translation response: {data}")
            translated_text = data.get("translated_text", text)
            
            # --- Transliteration to Latin Script (Banglish/Hinglish) ---
            if include_transliteration and target_code != "en-IN" and translated_text != text:
                romanized = self.transliterate_text(translated_text, target_lang_name, "english")
                if romanized:
                    translated_text = f"{translated_text}\n\n[ {romanized} ]"
                    
            return translated_text
        except requests.exceptions.HTTPError as e:
            print(f"❌ Sarvam Translation HTTP error: {e}")
            if e.response is not None:
                print(f"Details: {e.response.text}")
            return text  # Fallback to original text on error
        except Exception as e:
             print(f"❌ Sarvam Translation expected error: {e}")
             return text

    def transliterate_text(self, text: str, source_lang_name: str, target_lang_name: str = "english") -> str:
        """
        Transliterates text (e.g., Hindi script to Latin/Roman script).
        """
        if not text.strip(): return ""
        url = f"{self.base_url}/transliterate"
        source_code = get_sarvam_lang_code(source_lang_name)
        target_code = get_sarvam_lang_code(target_lang_name)
        
        payload = {
            "input": text,
            "source_language_code": source_code,
            "target_language_code": target_code
        }
        try:
            response = requests.post(url, headers=self.headers, json=payload, timeout=10)
            response.raise_for_status()
            data = response.json()
            return data.get("transliterated_text", "")
        except Exception as e:
            print(f"Transliteration error: {e}")
            return ""

    def detect_language(self, text: str) -> str:
        """
        Uses Sarvam AI's /text-lid to detect the language of the provided text.
        Returns the English name of the language (e.g., 'Hindi', 'Bengali').
        """
        if not text.strip(): return "english"
        url = f"{self.base_url}/text-lid"
        payload = {"input": text}
        
        try:
            response = requests.post(url, headers=self.headers, json=payload, timeout=10)
            response.raise_for_status()
            data = response.json()
            lang_code = data.get("language_code", "hi-IN")
            return self._lang_code_to_name(lang_code).lower()
        except Exception as e:
            print(f"❌ Sarvam LID (Language Detection) error: {e}")
            return "hindi"  # Default fallback

    def process_audio(self, audio_file_path: str, target_lang_name: str = "english") -> dict:
        """
        Two-step pipeline for voice translation with real language auto-detection:
        
        Step 1: /speech-to-text (Saaras v2) — transcribes audio in the ORIGINAL spoken language
                and returns `language_code` of the detected input language.
        Step 2: /translate — translates the original transcript to target_lang_name.
        
        This is the correct approach. Using /speech-to-text-translate always returns
        English (it's a speech→English translation endpoint), so language detection 
        from that endpoint always shows "English" for any input language.
        """
        headers = {
            "api-subscription-key": self.api_key or ""
        }

        # ── Step 1: Transcribe in original language & detect language ──────────
        stt_url = f"{self.base_url}/speech-to-text"
        try:
            # Determine file MIME type from extension
            ext = os.path.splitext(audio_file_path)[1].lower()
            mime_map = {
                ".wav": "audio/wav",
                ".mp3": "audio/mpeg",
                ".ogg": "audio/ogg",
                ".webm": "audio/webm",
                ".m4a": "audio/mp4",
            }
            mime_type = mime_map.get(ext, "audio/wav")

            with open(audio_file_path, 'rb') as f:
                files = {'file': (os.path.basename(audio_file_path), f, mime_type)}
                data = {
                    'model': 'saarika:v2.5',  # latest model, returns language_code for auto-detect
                    'language_code': 'unknown',  # 'unknown' triggers auto-detection
                    'with_timestamps': 'false',
                    'with_disfluencies': 'false',
                }
                print(f"Calling Saaras STT (speech-to-text) for language detection...")
                response = requests.post(stt_url, headers=headers, files=files, data=data, timeout=120)
                response.raise_for_status()
                stt_result = response.json()
                print(f"Saaras STT response: {stt_result}")

            original_transcript = stt_result.get("transcript", "")
            # Saaras /speech-to-text returns the detected language in 'language_code'
            detected_lang_code = (stt_result.get("language_code") or
                                  stt_result.get("detected_language_code") or "")
            detected_lang_name = self._lang_code_to_name(detected_lang_code)
            print(f"Detected language: {detected_lang_name} ({detected_lang_code})")

        except requests.exceptions.HTTPError as e:
            print(f"❌ Saaras STT HTTP error: {e}")
            if e.response is not None:
                print(f"Details: {e.response.text}")
            return {"transcript": "", "translated_text": "", "error": str(e),
                    "detected_language": "", "detected_language_code": ""}
        except Exception as e:
            print(f"❌ Saaras STT error: {e}")
            return {"transcript": "", "translated_text": "", "error": str(e),
                    "detected_language": "", "detected_language_code": ""}

        # ── Step 2: Translate original transcript → target language ──────────
        translated_text = ""
        if original_transcript and target_lang_name and target_lang_name.lower() != "auto":
            source_lang = detected_lang_name if detected_lang_name else "english"
            print(f"Translating from '{source_lang}' to '{target_lang_name}'...")
            translated_text = self.translate_text(original_transcript, target_lang_name, source_lang)

        return {
            "transcript": original_transcript,
            "translated_text": translated_text,
            "detected_language_code": detected_lang_code,
            "detected_language": detected_lang_name,
            "target_lang": target_lang_name,
        }


    def _lang_code_to_name(self, code: str) -> str:
        """Maps Sarvam language code (e.g. 'hi-IN') back to a display name."""
        mapping = {
            "as-IN": "Assamese", "bn-IN": "Bengali", "br-IN": "Bodo",
            "doi-IN": "Dogri", "en-IN": "English", "gu-IN": "Gujarati",
            "hi-IN": "Hindi", "kn-IN": "Kannada", "ks-IN": "Kashmiri",
            "kok-IN": "Konkani", "mai-IN": "Maithili", "ml-IN": "Malayalam",
            "mni-IN": "Manipuri", "mr-IN": "Marathi", "ne-IN": "Nepali",
            "or-IN": "Odia", "pa-IN": "Punjabi", "sa-IN": "Sanskrit",
            "sat-IN": "Santali", "sd-IN": "Sindhi", "ta-IN": "Tamil",
            "te-IN": "Telugu", "ur-IN": "Urdu",
        }
        return mapping.get(code, code)


    def process_document_vision(self, file_path: str) -> str:
        """
        Extracts text from a document. Since the exact Sarvam Vision /document/parse 
        endpoint requires specific whitelist/entitlements we might fallback to PyMuPDF
        locally as Vision is OCR focused.
        If we have a valid pdf/image, we extract its text to feed into translate.
        """
        # We will keep this as a stub that the pipeline.py can call,
        # but realistically the pipeline.py already has PyMuPDF extraction methods.
        # This will be fully activated when the exact Document Intelligence URL is available.
        print("Using local PyMuPDF extraction as fallback for Vision OCR if needed.")
        return ""

sarvam_service = SarvamService()
