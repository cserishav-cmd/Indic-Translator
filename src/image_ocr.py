"""
Image OCR Processing Module
Handles text extraction from images using Cloud-based APIs (Google Gemini Vision).
No local GPU required - all processing via Internet APIs.
"""

import os
from PIL import Image
from PIL import Image
import base64
import io
from dotenv import load_dotenv
from src.sarvam_service import sarvam_service

# Load environment variables
load_dotenv()


def encode_image_to_base64(image_path):
    """
    Convert image file to base64 string for API transmission.
    
    Args:
        image_path: Path to the image file
    
    Returns:
        str: Base64 encoded image string
    """
    try:
        with open(image_path, 'rb') as image_file:
            image_data = image_file.read()
            base64_image = base64.b64encode(image_data).decode('utf-8')
            return base64_image
    except Exception as e:
        print(f"❌ Failed to encode image: {e}")
        raise


def get_image_mime_type(image_path):
    """
    Determine MIME type from image file extension.
    
    Args:
        image_path: Path to the image file
    
    Returns:
        str: MIME type (e.g., 'image/png')
    """
    ext = os.path.splitext(image_path)[1].lower()
    mime_types = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
        '.bmp': 'image/bmp',
        '.webp': 'image/webp'
    }
    return mime_types.get(ext, 'image/jpeg')


def get_languages_for_ocr(target_lang):
    """
    Map target translation language to language names for OCR hint.
    Returns language name for better OCR accuracy.
    """
    lang_map = {
        'assamese': 'Assamese',
        'bengali': 'Bengali',
        'bodo': 'Bodo',
        'dogri': 'Dogri',
        'english': 'English',
        'gujarati': 'Gujarati',
        'hindi': 'Hindi',
        'kannada': 'Kannada',
        'kashmiri': 'Kashmiri',
        'konkani': 'Konkani',
        'maithili': 'Maithili',
        'malayalam': 'Malayalam',
        'manipuri': 'Manipuri',
        'marathi': 'Marathi',
        'nepali': 'Nepali',
        'odia': 'Odia',
        'punjabi': 'Punjabi',
        'sanskrit': 'Sanskrit',
        'santali': 'Santali',
        'sindhi': 'Sindhi',
        'tamil': 'Tamil',
        'telugu': 'Telugu',
        'urdu': 'Urdu'
    }
    
    return lang_map.get(target_lang.lower(), target_lang.capitalize())


def extract_text_from_image(image_path, target_lang='english'):
    """
    Extract text from image using cloud OCR (Google Gemini Vision API).
    
    Args:
        image_path: Path to the image file
        target_lang: Target language for translation/OCR hint
    
    Returns:
        str: Extracted text from the image
    """
    print(f"🔍 Performing cloud OCR using Google Gemini Vision API")
    try:
        import google.generativeai as genai
        import os
        from PIL import Image
        
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
             raise ValueError("GEMINI_API_KEY is missing in environment variables.")
        
        genai.configure(api_key=api_key)
        
        img = Image.open(image_path)
        
        model = genai.GenerativeModel('gemini-2.5-flash-lite')
        
        prompt = f"Extract all the readable text from this image exactly as it appears. Ensure the formatting is preserved as much as possible. Pay attention to the expected language context which might involve {target_lang}."
        
        response = model.generate_content([prompt, img])
        
        extracted_text = response.text
        
        if not extracted_text or not extracted_text.strip():
            raise Exception("No text could be extracted from the image by Gemini")
            
        print(f"✅ Cloud OCR extracted text successfully")
        print(f"   Length: {len(extracted_text)} characters")
        
        return extracted_text.strip()
        
    except ImportError:
        print("❌ google-generativeai not installed. Please `pip install google-generativeai`.")
        raise Exception("google-generativeai is not installed. Cannot perform image OCR.")
    except Exception as e:
        print(f"❌ OCR extraction failed: {e}")
        import traceback
        traceback.print_exc()
        raise


def translate_ocr_text(text, target_lang):
    """
    Translate extracted OCR text using Sarvam AI.
    
    Args:
        text: Text to translate
        target_lang: Target language for translation
    
    Returns:
        str: Translated text
    """
    if target_lang.lower() == 'auto':
        print("🌐 Target language is 'auto' - skipping translation.")
        return text.strip() if text else ""
        
    try:
        if not text or not text.strip():
            return ""
            
        print(f"🌐 Translating OCR text to {target_lang} using Sarvam AI...")
        
        try:
            # Enforcing 100% Sarvam AI for translation after OCR
            detected_lang_name = sarvam_service.detect_language(text)
            print(f"✅ Sarvam Detected OCR language: {detected_lang_name}")
            
            # Use Sarvam's translate_text with include_transliteration=False for OCR
            translated_text = sarvam_service.translate_text(text, target_lang, detected_lang_name, include_transliteration=False)
            return translated_text.strip()
        except Exception as e:
            print(f"⚠️ Sarvam translation failed ({e}). Returning original OCR text.")
            return text.strip()
            
    except Exception as e:
        print(f"❌ Translation process completely failed: {e}")
        raise


def process_image_file(image_path, target_lang, task_id=None, tasks=None):
    """
    Complete pipeline: OCR extraction + Translation for images.
    
    Args:
        image_path: Path to the image file
        target_lang: Target language for translation
        task_id: Optional task ID for progress tracking
        tasks: Optional tasks dictionary for progress updates
    
    Returns:
        dict: Contains original_text, translated_text, and download info
    """
    try:
        # Update progress: Starting OCR
        if task_id and tasks:
            tasks[task_id]["status"] = "processing"
            tasks[task_id]["progress"] = 10
        
        print(f"\n📸 Processing image: {os.path.basename(image_path)}")
        
        # Step 1: Extract text using OCR
        print("Step 1: Extracting text from image...")
        original_text = extract_text_from_image(image_path, target_lang)
        
        if not original_text or not original_text.strip():
            raise Exception("No text could be extracted from the image. The image may be blank or contain no readable text.")
        
        # Update progress: OCR complete
        if task_id and tasks:
            tasks[task_id]["progress"] = 50
        
        # Step 2: Translate the extracted text
        print("Step 2: Translating extracted text...")
        translated_text = translate_ocr_text(original_text, target_lang)
        
        # Update progress: Translation complete
        if task_id and tasks:
            tasks[task_id]["progress"] = 90
        
        # Step 3: Save translated text to file
        output_dir = "storage/translated"
        os.makedirs(output_dir, exist_ok=True)
        
        base_name = os.path.splitext(os.path.basename(image_path))[0]
        output_filename = f"{base_name}_{target_lang}_translated.txt"
        output_path = os.path.join(output_dir, output_filename)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"=== ORIGINAL TEXT ===\n\n{original_text}\n\n")
            f.write(f"=== TRANSLATED TEXT ({target_lang.upper()}) ===\n\n{translated_text}\n")
        
        print(f"✅ Saved translation to: {output_filename}")
        
        # Update progress: Complete
        if task_id and tasks:
            tasks[task_id]["progress"] = 100
        
        return {
            "original_text": original_text,
            "translated_text": translated_text,
            "translated_text_file": output_filename,
            "download_url": f"/download/{output_filename}"
        }
    
    except Exception as e:
        print(f"❌ Image processing failed: {e}")
        if task_id and tasks:
            tasks[task_id]["status"] = "error"
            tasks[task_id]["error"] = str(e)
        raise
