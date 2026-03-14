# Document Translator (doc_translator_anand)

A Python-based document translation tool that uses OCR and language models to translate text from images and documents into Indian languages.

## 🚀 Quick Start

### 1) Create & activate a virtual environment

```powershell
python -m venv translator_env
& .\translator_env\Scripts\Activate.ps1
```

### 2) Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3) Run the application

```powershell
python app.py
```

## 📁 Project Structure

- `app.py` - Main entry point for the web/CLI application.
- `src/` - Core translation and OCR logic.
- `templates/` - HTML templates for the web UI (if used).
- `static/` - Static assets (CSS, JS, fonts, images).
- `storage/` - Uploads and translated output.
- `tests/` - Unit tests.

## 🧪 Running Tests

```powershell
python -m pytest
```

## 🛠️ Notes

- This project relies on local models and/or APIs configured in `src/translator.py` and `src/gemini_translator.py`.
- Fonts for rendering Indian languages can be found under `fonts/`.

---

If you need help getting started or want to extend the translator to new languages, feel free to explore the `src/` modules and reach out with questions.