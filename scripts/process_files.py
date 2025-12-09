import os
import json
from dotenv import load_dotenv
from unstract.llmwhisperer import LLMWhispererClientV2
from unstract.llmwhisperer.client_v2 import LLMWhispererClientException

load_dotenv()

INPUT_DIR = "inputfiles"
OUTPUT_DIR = "outputfiles"

os.makedirs(OUTPUT_DIR, exist_ok=True)

client = LLMWhispererClientV2(
    base_url="https://llmwhisperer-api.us-central.unstract.com/api/v2",
    api_key=os.getenv("LLMWHISPERER_API_KEY")
)

# -----------------------------------------
# Helper: extract whisper hash reliably
# -----------------------------------------
def extract_whisper_hash(extraction):
    possible_keys = [
        "whisper_hash",
        "whisper_hash_id",
        "hash",
        "whisper_id",
        "job_id"
    ]

    for key in possible_keys:
        if key in extraction:
            return extraction[key]

    # If still missing, try nested structure
    for key in possible_keys:
        for k, v in extraction.items():
            if isinstance(v, dict) and key in v:
                return v[key]

    return None


# -----------------------------------------
# Process file
# -----------------------------------------
def process_file(file_path):
    try:
        result = client.whisper(
            file_path=file_path,
            wait_for_completion=True,
            wait_timeout=300,
            output_mode="layout_preserving",
        )

        extraction = result.get("extraction", {})

        # Save raw extraction JSON for debugging
        base = os.path.splitext(os.path.basename(file_path))[0]
        raw_path = os.path.join(OUTPUT_DIR, f"{base}_raw.json")
        with open(raw_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=4)

        print(f"Saved raw extraction JSON: {raw_path}")

        text = extraction.get("result_text", "")

        whisper_hash = extract_whisper_hash(extraction)

        if not whisper_hash:
            print("⚠️ Warning: Could not find whisper hash. Highlighting skipped.")
            return text, None

        return text, whisper_hash

    except LLMWhispererClientException as e:
        print(f"Error processing {file_path}: {e}")
        return None, None


# -----------------------------------------
# Save outputs
# -----------------------------------------
def save_results(filename, text, highlight_data):
    text_path = os.path.join(OUTPUT_DIR, f"{filename}.txt")
    hl_path = os.path.join(OUTPUT_DIR, f"{filename}_highlights.json")

    with open(text_path, "w", encoding="utf-8") as f:
        f.write(text or "")

    with open(hl_path, "w", encoding="utf-8") as f:
        json.dump(highlight_data or {}, f, indent=4)

    print(f"Saved text: {text_path}")
    print(f"Saved highlights: {hl_path}")


# -----------------------------------------
# Main runner
# -----------------------------------------
def main():
    for file in os.listdir(INPUT_DIR):
        file_path = os.path.join(INPUT_DIR, file)

        if not file.lower().endswith((".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".docx", ".xlsx")):
            continue

        print(f"\nProcessing: {file}")

        text, whisper_hash = process_file(file_path)

        filename_no_ext = os.path.splitext(file)[0]

        highlight_data = {}

        if whisper_hash:
            try:
                highlight_data = client.get_highlight_data(
                    whisper_hash=whisper_hash,
                    lines="1-5000"
                )
            except Exception as e:
                print(f"⚠️ Could not fetch highlights: {e}")

        save_results(filename_no_ext, text, highlight_data)


if __name__ == "__main__":
    main()
    