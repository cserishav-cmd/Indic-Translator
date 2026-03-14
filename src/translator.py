import time
import re
from src.sarvam_service import sarvam_service
from copy import deepcopy

# Define the batch size
BATCH_SIZE = 15


# --- NEW: Robust patterns to protect technical content ---
# We define them from most-specific to least-specific to avoid conflicts.
# e.g., We must find ```...``` before `...`, and $$...$$ before $...$
PROTECTION_PATTERNS = [
    # 1. Fenced Code Blocks (```...```)
    {"name": "CODE_BLOCK", "pattern": re.compile(r"(```.*?```)", re.DOTALL)},
    # 2. Display Math ($$...$$)
    {"name": "MATH_DISP", "pattern": re.compile(r"(\$\$.*?\$\$)", re.DOTALL)},
    # 3. Inline Code (`...`)
    {"name": "CODE_INLINE", "pattern": re.compile(r"(`.*?`)")},
    # 4. Inline Math ($...$)
    {"name": "MATH_INLINE", "pattern": re.compile(r"(\$.*?\$)", re.DOTALL)},
    # 5. Common Symbols (©, ®, ™)
    {"name": "SYM", "pattern": re.compile(r"([©®™])")},
]

def _get_system_prompt(target_lang):
    """
    Creates a detailed system prompt for high-accuracy technical document translation.
    This prompt instructs the AI on how to handle placeholders for code and math.
    """
    return f"""
    You are an expert technical document translator. Your task is to translate a batch of text elements from English to {target_lang}.

    RULES:
    1.  **Translate Content:** Accurately translate the text.
    2.  **Handle Placeholders:** The text contains placeholders for technical content.
        * Placeholders look like `[CODE_BLOCK_1]`, `[MATH_INLINE_2]`, `[SYM_0]`, etc.
        * These placeholders represent code, equations, or symbols that MUST NOT be translated or altered.
        * You MUST preserve these placeholders *exactly as-is* in their original position in the translated text.
        * Example Input: "This is `[CODE_INLINE_0]` and `[MATH_INLINE_1]`."
        * Example Output (to French): "Ceci est `[CODE_INLINE_0]` et `[MATH_INLINE_1]`."
    3.  **Handle Headings:** You SHOULD translate common structural headings (e.g., "Introduction", "Conclusion", "Appendix"). You SHOULD NOT translate proper nouns or specific titles (e.g., "A Study of Finches").
    4.  **Preserve Formatting:** Maintain all original line breaks and paragraph structure within each element.
    5.  **Output Format:** The user will provide elements separated by "|||". You MUST provide *only* the translated text for each element, separated by the same "|||" separator. The number of output elements must exactly match the input.
    """

def _protect_content(text):
    """
    Iteratively finds and replaces all technical content (code, math)
    with placeholders.
    
    Returns:
        - protected_text (str): The text with placeholders.
        - restoration_map (dict): A map of {placeholder: original_content}
    """
    restoration_map = {}
    counters = {p["name"]: 0 for p in PROTECTION_PATTERNS}
    
    protected_text = text

    for item in PROTECTION_PATTERNS:
        name = item["name"]
        pattern = item["pattern"]
        
        # We need a function to handle the replacement so we can increment the counter
        def replacer(match):
            original_content = match.group(1)
            placeholder_key = f"[{name}_{counters[name]}]"
            counters[name] += 1
            
            restoration_map[placeholder_key] = original_content
            return placeholder_key

        protected_text = pattern.sub(replacer, protected_text)
        
    return protected_text, restoration_map

def _restore_content(protected_text, restoration_map):
    """
    Restores the original technical content from the placeholders.
    """
    if not restoration_map:
        return protected_text

    restored_text = protected_text
    try:
        # Restore in reverse order of placeholder keys (most nested first)
        # This isn't strictly necessary with our current regex, but it's safer.
        for placeholder, original in sorted(restoration_map.items(), key=lambda x: x[0], reverse=True):
            restored_text = restored_text.replace(placeholder, original)
    except Exception as e:
        print(f"⚠️ Warning: Content restoration failed. {e}")
        return protected_text # Return text with placeholders if restore fails
    
    return restored_text


def _translate_batch(batch, target_lang, system_prompt):
    """
    Translates a single batch of text elements using the provided system prompt.
    """
    # 1. Prepare batch and protect content
    original_texts = []
    restoration_maps = []

    for el in batch:
        text = el.get("text", "")
        
        # Protect all technical content (code, math, etc.)
        protected_text, restoration_map = _protect_content(text)

        original_texts.append(protected_text)
        restoration_maps.append(restoration_map)

    # 2. Translate in chunks to respect Sarvam's 1000 character limit per API call
    translated_batch_texts = []
    
    current_chunk_texts = []
    current_chunk_length = 0
    MAX_CHUNK_CHARS = 900  # Safety buffer below 1000 limit

    def translate_and_append_chunk(chunk):
        """Helper to translate a prepared chunk of texts."""
        if not chunk: return True
        
        import re
        separator = "\n\n<SEP>\n\n"
        prompt_string = separator.join(chunk)
        try:
            translated_content = sarvam_service.translate_text(prompt_string, target_lang, include_transliteration=False)
            # Split case-insensitively and handle potential extra spaces added around the tag
            translated_pieces = re.split(r'\s*<SEP>\s*', translated_content.strip(), flags=re.IGNORECASE)
            
            # If the API messed up the separator formatting, we fallback
            if len(translated_pieces) != len(chunk):
                raise ValueError(f"Mismatch in chunk translation: expected {len(chunk)} pieces, got {len(translated_pieces)}")
                
            translated_batch_texts.extend(translated_pieces)
            return True
            
        except Exception as e:
            print(f"⚠️ Sarvam chunk translation failed ({e}). Falling back to individual Sarvam calls for this chunk...")
            for text_to_translate in chunk:
                if text_to_translate.strip():
                    try:
                        t = sarvam_service.translate_text(text_to_translate, target_lang, include_transliteration=False)
                        translated_batch_texts.append(t if t else text_to_translate)
                    except Exception as fallback_e:
                        print(f"❌ Individual Sarvam call failed: {fallback_e}")
                        translated_batch_texts.append(text_to_translate)
                else:
                    translated_batch_texts.append(text_to_translate)
            return True

    # Process all texts into chunks
    for text in original_texts:
        text_len = len(text)
        
        # Scenario 1: The single text is massive and exceeds the limit itself.
        if text_len > MAX_CHUNK_CHARS:
            # Send current chunk first
            if current_chunk_texts:
                if not translate_and_append_chunk(current_chunk_texts): return None
                current_chunk_texts = []
                current_chunk_length = 0
                
            # Translate the massive text separately using Sarvam by splitting into smaller pieces
            print(f"⚠️ Single text of length {text_len} exceeds Sarvam API limit. Splitting for Sarvam processing.")
            if text.strip():
                chunk_size = 800
                translated_parts = []
                for i in range(0, text_len, chunk_size):
                    part = text[i:i+chunk_size]
                    try:
                        t = sarvam_service.translate_text(part, target_lang)
                        translated_parts.append(t if t else part)
                    except Exception as large_fallback_e:
                        print(f"❌ Sarvam portion translation failed: {large_fallback_e}")
                        translated_parts.append(part)
                translated_batch_texts.append(" ".join(translated_parts))
            else:
                translated_batch_texts.append(text)
                
        # Scenario 2: Adding this text to current chunk exceeds limit. 
        # So send current chunk, start a new one.
        elif current_chunk_length + text_len + (len(current_chunk_texts) * 3) > MAX_CHUNK_CHARS:
            if not translate_and_append_chunk(current_chunk_texts): return None
            current_chunk_texts = [text]
            current_chunk_length = text_len
            
        # Scenario 3: Text fits in current chunk.
        else:
            current_chunk_texts.append(text)
            current_chunk_length += text_len

    # Translate the final chunk
    if current_chunk_texts:
        if not translate_and_append_chunk(current_chunk_texts): return None

    # 5. Verify batch length total
    if len(translated_batch_texts) != len(batch):
        print(f"⚠️ Warning: Mismatch in total translated batch length. Got {len(translated_batch_texts)}, expected {len(batch)}. Falling back.")
        return None  # Signal failure

    # 6. Restore placeholders and create new elements
    restored_elements = []
    for i, el in enumerate(batch):
        translated_txt = translated_batch_texts[i]
        restoration_map = restoration_maps[i]

        # Restore all protected content
        restored = _restore_content(translated_txt, restoration_map)

        new_el = deepcopy(el)
        new_el["text"] = restored.strip()
        restored_elements.append(new_el)
    
    return restored_elements


def translate_elements(elements, target_lang, task_id=None, tasks=None):
    """
    Translates a list of document elements in batches, showing progress.
    """
    from copy import deepcopy
    if target_lang.lower() == 'auto':
        print(f"--- Skipping translation (target is auto) for {len(elements)} elements ---")
        return deepcopy(elements)

    print(f"--- Starting translation of {len(elements)} elements to {target_lang} ---")
    translated_elements = []
    total_elements = len(elements)
    
    # Remove system prompt logic as Sarvam strictly handles translation implicitly without instruction prompts
    system_prompt = ""

    for i in range(0, total_elements, BATCH_SIZE):
        batch = elements[i:i + BATCH_SIZE]
        
        # Update progress
        progress = (i / total_elements) * 100
        if task_id and tasks:
            tasks[task_id]["progress"] = 30 + (progress * 0.6) # Translation is 30% -> 90%
        print(f"  Translating batch {i // BATCH_SIZE + 1}/{(total_elements + BATCH_SIZE - 1) // BATCH_SIZE}...")

        try:
            restored_batch = _translate_batch(batch, target_lang, system_prompt)
            
            if restored_batch is None:
                # If translation failed, append original batch to avoid data loss
                print("  Batch translation failed, appending original elements.")
                translated_elements.extend(deepcopy(batch))
            else:
                translated_elements.extend(restored_batch)

        except Exception as e:
            print(f"❌ Error during batch translation to {target_lang}: {e}")
            # Append original batch on error
            translated_elements.extend(deepcopy(batch))
        
        time.sleep(1) # To respect API rate limits

    print("--- Translation complete ---")
    return translated_elements

