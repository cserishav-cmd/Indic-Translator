from flask import Flask, render_template, request, redirect, send_from_directory, url_for, jsonify
import os
import threading
import uuid
from src.pipeline import process_file
from src.image_ocr import process_image_file
from src.sarvam_service import sarvam_service


app = Flask(__name__)

UPLOAD_FOLDER = "storage/uploads"
TRANSLATED_FOLDER = "storage/translated"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(TRANSLATED_FOLDER, exist_ok=True)

# --- NEW: In-memory task tracker ---
# In a production app, you'd use a database or Redis
tasks = {}

def run_translation_task(task_id, file_path, target_lang, output_format=None):
    """
    Enhanced wrapper for document translation with format conversion support.
    """
    global tasks
    try:
        tasks[task_id]["status"] = "processing"
        tasks[task_id]["progress"] = 0
        
        # Pass output_format to process_file
        translated_file_paths_dict = process_file(
            file_path, 
            target_lang, 
            output_format,  # NEW parameter
            task_id, 
            tasks
        )
        
        # Extract the translated file path
        # translated_file_paths_dict structure: {target_lang: filename} e.g., {"hindi": "document_hindi.pdf"}
        translated_file = None
        if translated_file_paths_dict:
            # The dict contains target_lang as key and filename as value
            if target_lang in translated_file_paths_dict:
                translated_file = translated_file_paths_dict[target_lang]
            else:
                # Fallback: get the first available value
                for lang, filename in translated_file_paths_dict.items():
                    if filename:
                        translated_file = filename
                        break
        
        # Check if file was actually created
        if translated_file:
            file_exists = os.path.exists(os.path.join(TRANSLATED_FOLDER, translated_file))
            if not file_exists:
                raise Exception(f"Translated file '{translated_file}' was not found in storage")
        
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["output_files"] = translated_file_paths_dict
        tasks[task_id]["translated_file"] = translated_file
        
        # Add download URL if file exists
        if translated_file:
            tasks[task_id]["download_url"] = f"/download/{translated_file}"
            print(f"✅ Translation completed. Download URL: {tasks[task_id]['download_url']}")
        else:
            raise Exception("No translated file was generated")

    except Exception as e:
        print(f"❌ An unexpected error occurred: {e}")
        import traceback
        traceback.print_exc()
        tasks[task_id]["status"] = "error"
        tasks[task_id]["error"] = f"An unexpected error occurred: {str(e)}"


def run_image_ocr_task(task_id, file_path, target_lang):
    """
    Wrapper for image OCR and translation processing.
    """
    global tasks
    try:
        tasks[task_id]["status"] = "processing"
        tasks[task_id]["progress"] = 0
        
        # Process image with OCR
        result = process_image_file(file_path, target_lang, task_id, tasks)
        
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["original_text"] = result["original_text"]
        tasks[task_id]["translated_text"] = result["translated_text"]
        tasks[task_id]["translated_text_file"] = result["translated_text_file"]
        tasks[task_id]["download_url"] = result["download_url"]
        
        print(f"✅ Image OCR and translation completed. Download URL: {result['download_url']}")

    except Exception as e:
        print(f"❌ Image OCR error: {e}")
        import traceback
        traceback.print_exc()
        tasks[task_id]["status"] = "error"
        tasks[task_id]["error"] = f"Image processing failed: {str(e)}"


@app.route("/")
def index():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
@app.route("/upload_document", methods=["POST"])
def upload_document():
    """
    Upload handler for PDF and DOCX documents.
    """
    global tasks
    
    if "file" not in request.files:
        return jsonify({"error": "No file part in request."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    # Type assertion for linter - file.filename is guaranteed to be str here
    filename: str = file.filename if file.filename else "document.pdf"
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(file_path)
    print(f"✅ Uploaded document to {file_path}")

    try:
        target_lang = request.form.get("target_lang", "hindi")
        output_format = request.form.get("output_format", None)
        print(f"✅ Target: {target_lang}, Format: {output_format or 'original'}")
        
        # Create task
        task_id = str(uuid.uuid4())
        tasks[task_id] = {"status": "starting", "progress": 0}

        # Start the background thread for document translation
        thread = threading.Thread(
            target=run_translation_task,
            args=(task_id, file_path, target_lang, output_format)
        )
        thread.start()
        
        # Return the task_id to the client
        return jsonify({"task_id": task_id})

    except Exception as e:
        print(f"❌ An unexpected error occurred during document upload: {e}")
        return jsonify({"error": f"An unexpected error occurred: {str(e)}"}), 500


@app.route("/upload_image", methods=["POST"])
def upload_image():
    """
    Upload handler for image files (PNG, JPG, JPEG) with OCR processing.
    """
    global tasks
    
    if "file" not in request.files:
        return jsonify({"error": "No file part in request."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    # Type assertion for linter
    filename: str = file.filename if file.filename else "image.png"
    
    # Validate image file extension
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ['.png', '.jpg', '.jpeg']:
        return jsonify({"error": "Invalid file type. Please upload PNG, JPG, or JPEG images."}), 400
    
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(file_path)
    print(f"✅ Uploaded image to {file_path}")

    try:
        target_lang = request.form.get("target_lang", "hindi")
        print(f"✅ Target language for OCR: {target_lang}")
        
        # Create task
        task_id = str(uuid.uuid4())
        tasks[task_id] = {"status": "starting", "progress": 0}

        # Start the background thread for image OCR
        thread = threading.Thread(
            target=run_image_ocr_task,
            args=(task_id, file_path, target_lang)
        )
        thread.start()
        
        # Return the task_id to the client
        return jsonify({"task_id": task_id})

    except Exception as e:
        print(f"❌ An unexpected error occurred during image upload: {e}")
        return jsonify({"error": f"An unexpected error occurred: {str(e)}"}), 500


@app.route("/status/<task_id>")
@app.route("/task_status/<task_id>")
def status(task_id):
    """
    Route that allows the client to poll for the status of a task.
    Supports both /status/<task_id> and /task_status/<task_id> routes.
    """
    global tasks
    task = tasks.get(task_id)
    if not task:
        return jsonify({"status": "not_found"}), 404
    
    return jsonify(task)


@app.route("/download/<filename>")
def download(filename):
    """
    Download translated file from storage.
    """
    try:
        file_path = os.path.join(TRANSLATED_FOLDER, filename)
        if not os.path.exists(file_path):
            print(f"❌ Download failed: File not found - {file_path}")
            return jsonify({"error": "File not found"}), 404
        
        print(f"✅ Serving download: {filename}")
        return send_from_directory(TRANSLATED_FOLDER, filename, as_attachment=True)
    except Exception as e:
        print(f"❌ Download error: {e}")
        return jsonify({"error": f"Download failed: {str(e)}"}), 500

@app.route("/translate_text", methods=["POST"])
def translate_text_route():
    """
    Route for text translation using Sarvam AI.
    """
    try:
        data = request.get_json()
        if not data:
             return jsonify({"error": "Invalid JSON"}), 400
             
        text = data.get('text', '')
        source_lang = data.get('source_lang', 'auto')
        target_lang = data.get('target_lang', 'hindi')
        enable_deep_analysis = data.get('enable_deep_analysis', False)
        
        if not text:
            return jsonify({"error": "No text provided"}), 400

        # Prevent 400 error from Sarvam or unnecessary API calls when source matches target
        if source_lang.lower() == target_lang.lower():
            if enable_deep_analysis:
                return jsonify({
                    "translated_text": text,
                    "original_text": text,
                    "target_lang": target_lang,
                    "deep_analysis": {"transliteration": "-", "tone": "Original", "cultural_context": "Text matches the target language closely.", "alternatives": []}
                })
            else:
                return jsonify({
                    "translated_text": text,
                    "original_text": text,
                    "target_lang": target_lang
                })
            
        if enable_deep_analysis:
            from src.gemini_translator import translate_idiomatic
            result = translate_idiomatic(text, target_lang, source_lang)
            return jsonify({
                "translated_text": result.get("translated_text", ""),
                "original_text": text,
                "target_lang": target_lang,
                "deep_analysis": result.get("deep_analysis", {})
            })
        else:
            # Enforcing 100% Sarvam AI for normal translation processing
            detected_lang_name = None
            if source_lang.lower() == 'auto':
                try:
                    detected_lang_name = sarvam_service.detect_language(text)
                    print(f"✅ Sarvam Auto-Detected language: {detected_lang_name}")
                    translated_text = sarvam_service.translate_text(text, target_lang, detected_lang_name)
                except Exception as e:
                    print(f"⚠️ Sarvam auto-detect translation failed: {e}")
                    translated_text = text # Fallback to original text on severe error
            else:
                translated_text = sarvam_service.translate_text(text, target_lang, source_lang)
                
            return jsonify({
                "translated_text": translated_text,
                "original_text": text,
                "target_lang": target_lang,
                "detected_source_lang": detected_lang_name
            })
    except Exception as e:
        print(f"❌ Text translation error: {e}")
        return jsonify({"error": f"Translation failed: {str(e)}"}), 500

@app.route("/upload_audio", methods=["POST"])
def upload_audio_route():
    """
    Route for audio transcription and translation using Saaras V3.
    """
    if "audio" not in request.files:
         return jsonify({"error": "No audio file provided"}), 400
         
    file = request.files["audio"]
    target_lang = request.form.get("target_lang", "hindi")
    
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400
        
    filename = str(uuid.uuid4()) + os.path.splitext(file.filename or ".wav")[1] or ".wav"
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(file_path)
    
    try:
        result = sarvam_service.process_audio(file_path, target_lang)
        if result.get("error"):
            return jsonify({"error": result["error"]}), 500
            
        return jsonify({
            "transcript": result.get("transcript"),
            "translated_text": result.get("translated_text"),
            "detected_language": result.get("detected_language", ""),
            "detected_language_code": result.get("detected_language_code", ""),
            "target_lang": target_lang
        })
    except Exception as e:
         return jsonify({"error": str(e)}), 500

@app.route("/generate_audio_doc", methods=["POST"])
def generate_audio_doc():
    """
    Route for generating a Word document from translated audio text.
    """
    from docx import Document as DocxDocument
    
    try:
        data = request.get_json()
        if not data:
             return jsonify({"error": "Invalid JSON"}), 400
             
        translated_text = data.get('translated_text', '')
        original_text = data.get('original_text', '')
        target_lang = data.get('target_lang', 'unknown')
        
        if not translated_text:
            return jsonify({"error": "No translated text provided"}), 400
            
        doc = DocxDocument()
        doc.add_heading('Voice Translation Dialog', 0)
        
        doc.add_heading('Original Transcript:', level=1)
        doc.add_paragraph(original_text)
        
        doc.add_heading(f'Translated Text ({target_lang}):', level=1)
        doc.add_paragraph(translated_text)
        
        filename = f"voice_translation_{uuid.uuid4().hex[:8]}.docx"
        file_path = os.path.join(TRANSLATED_FOLDER, filename)
        
        doc.save(file_path)
        
        return jsonify({
            "message": "Document generated successfully",
            "download_url": f"/download/{filename}",
            "filename": filename
        })
        
    except Exception as e:
        print(f"❌ Document generation error: {e}")
        return jsonify({"error": f"Document generation failed: {str(e)}"}), 500

if __name__ == "__main__":
    # Run on 0.0.0.0 to make it accessible on your network
    # Your friends can connect using your computer's IP address and port 5000
    # --- FIX: Changed host to 127.0.0.1 for better tunnel compatibility ---
    app.run(debug=True, host='127.0.0.1', port=8080)

