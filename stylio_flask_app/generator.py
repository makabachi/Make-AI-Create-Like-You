#This cell is for me to use correct gpu for training. I have 2 GPUs, but I want to use the second one for training. The first one is used for other tasks.
import os
import torch

# Physical GPU 1 = RX 9070 XT
#os.environ["HIP_VISIBLE_DEVICES"] = "1"
#os.environ["HF_HUB_DISABLE_XET"] = "1"

print("GPU available:", torch.cuda.is_available())

if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
else:
    print("No compatible GPU detected by PyTorch")

if torch.cuda.is_available():
    device = "cuda"
elif torch.backends.mps.is_available():
    device = "mps"
else:
    device = "cpu"

print(f"Using device: {device}", flush=True)

from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel

#optinal. I use it because I want to use my amd gpu. Otherwise it will get error
#torch.backends.cuda.enable_flash_sdp(False)
#torch.backends.cuda.enable_mem_efficient_sdp(False)

import sys
import sqlite3
from pathlib import Path
from models import Evaluator

def generate_text(model_name, adapter_path, prompt):
    supports_bf16 = torch.cuda.is_bf16_supported()

    #if ur GPU supports bfloat16 then use it
    compute_dtype = (
        torch.bfloat16 if supports_bf16
        else torch.float16
    )

    #load_in_4bit will reduce memory useage. 
    #bnb_4bit_quant_type is recommended
    #bnb_4bit_compute_dtype store in 4 bit but compute in 16 bit. depend on ur gpu
    #bnb_4bit_use_double_quant save more memory useage. Not really clear what it is yet
    quantization_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
    )
    base_model = AutoModelForCausalLM.from_pretrained(
        model_name,
        quantization_config=quantization_config,
        dtype=compute_dtype,
        device_map="auto",
    )

    model = PeftModel.from_pretrained(
        base_model,
        adapter_path
    )

    tokenizer = AutoTokenizer.from_pretrained(adapter_path)

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    inputs = tokenizer.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
        enable_thinking=False
    ).to(model.device)

    outputs = model.generate(
        **inputs,
        max_new_tokens=1000
    )

    generated_text = tokenizer.decode(
        outputs[0][inputs["input_ids"].shape[-1]:],
        skip_special_tokens=True
    )
    return generated_text



def main():
    generated_id = int(sys.argv[1])
    db_path = sys.argv[2]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        # Fetch job and corresponding adapter
        job = conn.execute("""
            SELECT
                g.prompt,
                p.adapter_path,
                p.base_model,
                g.profile_id
            FROM generated AS g
            JOIN writing_profiles AS p
                ON g.profile_id = p.profile_id
                AND g.user_id = p.user_id
            WHERE g.generation_id = ?
              AND g.status = 'processing'
              AND p.status = 'ready'
        """, (generated_id,)).fetchone()

        if job is None:
            raise ValueError("Generation job not found or not ready")

        prompt = job["prompt"]
        adapter_path = job["adapter_path"]
        base_model = job["base_model"]
        profile_id = job["profile_id"]

        generated_text = generate_text(base_model, adapter_path, prompt)

        if not isinstance(generated_text, str):
            raise ValueError("Generator must return a string")

        # Save generated result to file
        output_dir = Path(__file__).resolve().parent / "generated_texts"
        output_dir.mkdir(parents=True, exist_ok=True)

        output_path = output_dir / f"{generated_id}.txt"
        output_path.write_text(generated_text, encoding="utf-8")

        analyzer = Evaluator()

        analyzer.evaluate(generated_text, profile_id, generated_id, db_path=db_path)

        # Mark job as ready
        conn.execute("""
            UPDATE generated
            SET generated = ?, status = 'ready'
            WHERE generation_id = ?
        """, (str(output_path.resolve()), generated_id))

        conn.commit()

    except Exception:
        conn.execute("""
            UPDATE generated
            SET status = 'failed'
            WHERE generation_id = ?
              AND status = 'processing'
        """, (generated_id,))
        conn.commit()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    main()
