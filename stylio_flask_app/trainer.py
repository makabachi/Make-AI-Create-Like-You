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
    modelName = "mistralai/Mistral-7B-Instruct-v0.2"

elif torch.backends.mps.is_available():
    device = "mps"
    modelName = "mistralai/Mistral-7B-Instruct-v0.2"

else:
    device = "cpu"
    modelName = "Qwen/Qwen2.5-0.5B-Instruct"

print(f"Using device: {device}", flush=True)

from transformers import AutoModelForCausalLM, BitsAndBytesConfig
from peft import LoraConfig, PeftModel
from datasets import Dataset
from trl import SFTConfig, SFTTrainer
import json

#optinal. I use it because I want to use my amd gpu. Otherwise it will get error
#torch.backends.cuda.enable_flash_sdp(False)
#torch.backends.cuda.enable_mem_efficient_sdp(False)

def train_model(training_samples, job_id, learning_rate, epochs, previous_adapter=None):

    dataset = Dataset.from_list(training_samples)

    # model configuration
    MODEL_NAME = modelName
    OUTPUT_DIR = f"./trained_adapters/{job_id}"

    supports_bf16 = torch.cuda.is_bf16_supported()

    #if ur GPU supports bfloat16 then use it
    supports_bf16 = (torch.cuda.is_available() and torch.cuda.is_bf16_supported())

    supports_fp16 = (torch.cuda.is_available() and not supports_bf16)

    if supports_bf16:
        compute_dtype = torch.bfloat16
    elif supports_fp16:
        compute_dtype = torch.float16
    else:
        compute_dtype = torch.float32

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

    #r is rank. Need to try 8, 16, 32, 64, Larger learn more parameters cause more memory useage but result better
    #lora_alpha decide scalar factor. in common set double of r to maintain scaling factor = 2
    #lora_dropout is dropout rate. ramdomly forget sth to prevent overfitting
    #target_modules are the modules that will be trained with LoRA. q_proj = Query projection. k_proj = Key projection. v_proj = Value projection. o_proj = Output projection. gate_proj = Gate projection. up_proj = Up projection. down_proj = Down projection.
    lora_config = LoraConfig(
        r=32,
        lora_alpha=64,
        lora_dropout=0.05,

        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],

        bias="none",
        task_type="CAUSAL_LM",
    )

    # LoRA configuration
    training_config = SFTConfig(
        output_dir=OUTPUT_DIR,

        num_train_epochs=epochs,

        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        dataloader_pin_memory=torch.cuda.is_available(),

        learning_rate=learning_rate,
        max_length=2048,

        completion_only_loss=True,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        },

        eval_strategy="no",
        load_best_model_at_end=False,
    
        save_strategy="no",

        logging_steps=1,

        bf16=supports_bf16,
        fp16=supports_fp16,

        report_to="none",
        seed=42,

        model_init_kwargs={
            "dtype": compute_dtype,
            "use_cache": False,
            "quantization_config": quantization_config
        },
    )

    if previous_adapter:
        # Load the original base model
        base_model = AutoModelForCausalLM.from_pretrained(
            MODEL_NAME,
            quantization_config=quantization_config,
            dtype=compute_dtype,
            device_map="auto"
        )

        base_model.config.use_cache = False

        # Load previous LoRA weights for continued training
        model = PeftModel.from_pretrained(
            base_model,
            previous_adapter,
            is_trainable=True
        )

        # already initialized during first training
        training_config.model_init_kwargs = None

        trainer = SFTTrainer(
            model=model,
            args=training_config,
            train_dataset=dataset
        )
    else:
        # existing SFTConfig
        trainer = SFTTrainer(
            model=MODEL_NAME,
            args=training_config,
            train_dataset=dataset,
            peft_config=lora_config
        )

    trainer.train()

    adapter_path = f"./trained_adapters/{job_id}"

    trainer.save_model(adapter_path)

    return adapter_path, modelName
