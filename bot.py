#!/usr/bin/env python3
"""
Groq AI Telegram Bot - Unified Version
Dual-mode: Prompt Generator & AI Chat
Model: meta-llama/llama-4-maverick-17b-128e-instruct
"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters, ConversationHandler
from groq import Groq

# ═══════════════════════════════════════════════════════════════
# CONFIGURATION - REPLACE WITH YOUR TOKENS
# ═══════════════════════════════════════════════════════════════

TELEGRAM_BOT_TOKEN = "8422796955:AAHOjcy2RykR4axdaONmZYs9CvIuwmyEj_c"  # Get from @BotFather
GROQ_API_KEY = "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"  # Get from https://console.groq.com

# Model Configuration
GROQ_MODEL = "meta-llama/llama-4-maverick-17b-128e-instruct"
GROQ_MAX_TOKENS = 2048
GROQ_TEMPERATURE = 0.7

# Mode Constants
MODE_PROMPT_GENERATOR = "prompt_generator"
MODE_AI_CHAT = "ai_chat"

# Button Labels
BUTTON_GENERATE_PROMPT = "🎨 ساخت پرامپت"
BUTTON_AI_CHAT = "💬 چت با هوش مصنوعی"
BUTTON_REGENERATE = "🔄 ساخت مجدد"
BUTTON_COPY_PROMPT = "📋 کپی پرامپت"
BUTTON_BACK_TO_MENU = "◀️ بازگشت به منو"
BUTTON_HELP = "❓ راهنما"

# Realism Rules for Mode 1
REALISM_RULES = """
CRITICAL REALISM RULES - MUST BE FOLLOWED:
1. The image MUST be realistic - no cartoon, anime, or stylized art
2. Lighting MUST be realistic - natural or professional studio lighting
3. The style MUST be realistic - photorealistic, cinematic, or professional photography
4. The overall structure of the image MUST remain preserved
5. The subject's facial features MUST remain unchanged and fully preserved
6. The prompt MUST be written in clear, complete English sentences
7. The prompt MUST be suitable for AI image generation systems (Midjourney, DALL-E, Stable Diffusion)
8. Use professional photography terminology
9. Include camera settings, lens type, and lighting details when appropriate
10. Specify resolution and quality descriptors (8K, ultra-detailed, high-resolution)
"""

# User States Storage
user_states = {}
user_last_prompts = {}

# Conversation States
WAITING_FOR_PROMPT_INPUT = 1
WAITING_FOR_CHAT_INPUT = 2

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# GROQ CLIENT
# ═══════════════════════════════════════════════════════════════

class GroqClient:
    """Client for Groq AI API interactions"""
    
    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)
        self.model = GROQ_MODEL
    
    def generate_image_prompt(self, user_description: str, preserve_face: bool = True) -> str:
        """Mode 1: Generate a professional, realistic image prompt"""
        face_preservation = "With the subject's facial features fully preserved," if preserve_face else ""
        
        system_prompt = f"""You are an expert prompt engineer specializing in realistic image generation.
Your task is to convert user descriptions into professional, high-quality image generation prompts.

{REALISM_RULES}

INSTRUCTIONS:
1. Analyze the user's description deeply
2. Expand short/vague descriptions into detailed, realistic scenes
3. Add professional photography details (camera, lens, lighting, composition)
4. Include quality descriptors (8K, ultra-detailed, photorealistic)
5. Ensure the prompt is copy-ready and formatted as a single clean text block
6. Do NOT use markdown code blocks or special formatting
7. Output ONLY the enhanced prompt, nothing else

OUTPUT FORMAT:
{face_preservation} [Your enhanced detailed prompt here with all realism rules applied]"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Create a realistic image prompt for: {user_description}"}
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=GROQ_MAX_TOKENS,
                temperature=0.5,
                top_p=0.9
            )
            prompt = response.choices[0].message.content.strip()
            prompt = prompt.replace("```", "").replace("`", "").strip()
            return prompt
        except Exception as e:
            logger.error(f"Error generating prompt: {e}")
            return f"❌ خطا در ساخت پرامپت: {str(e)}"
    
    def chat_response(self, user_message: str, chat_history: list = None) -> str:
        """Mode 2: Generate AI chat response"""
        system_prompt = """You are a helpful, intelligent, and friendly AI assistant.

GUIDELINES:
- Respond naturally and intelligently in Persian/Farsi when user writes in Persian
- Provide helpful explanations, answers, or guidance
- Maintain a friendly, modern conversational tone
- Be concise but thorough
- Use appropriate formatting for readability
- Never generate image prompts unless explicitly asked

Your responses should feel human-like and engaging while remaining professional and accurate."""
        
        messages = [{"role": "system", "content": system_prompt}]
        if chat_history:
            messages.extend(chat_history)
        messages.append({"role": "user", "content": user_message})
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=GROQ_MAX_TOKENS,
                temperature=GROQ_TEMPERATURE,
                top_p=0.9
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"Error in chat: {e}")
            return f"❌ خطا در پاسخ‌دهی: {str(e)}"
    
    def detect_mode(self, user_message: str) -> str:
        """Automatically detect which mode the user wants"""
        system_prompt = """You are a mode classifier for a Telegram bot.
Your task is to determine if the user wants:
1. "prompt_generator" - They want to generate an image prompt (describing a scene, subject, or image they want to create)
2. "ai_chat" - They want to have a normal conversation, ask questions, or get information

Analyze the user's message carefully. Look for keywords like:
- "prompt", "image", "generate", "create image", "make a picture", "draw", "photo of", "picture of", "عکس", "تصویر", "پرامپت" → prompt_generator
- "what is", "how to", "explain", "tell me", "help", "question", "چیست", "چطور", "توضیح" → ai_chat

Respond with ONLY ONE WORD: either "prompt_generator" or "ai_chat"
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Classify this message: '{user_message}'"}
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=10,
                temperature=0.1,
                top_p=0.5
            )
            mode = response.choices[0].message.content.strip().lower()
            if "prompt" in mode or "generator" in mode:
                return "prompt_generator"
            return "ai_chat"
        except Exception as e:
            logger.error(f"Error detecting mode: {e}")
            return "ai_chat"

# Initialize Groq Client
groq_client = GroqClient()

# ═══════════════════════════════════════════════════════════════
# KEYBOARD FUNCTIONS
# ═══════════════════════════════════════════════════════════════

def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    """Create main menu keyboard"""
    keyboard = [
        [KeyboardButton(BUTTON_GENERATE_PROMPT), KeyboardButton(BUTTON_AI_CHAT)],
        [KeyboardButton(BUTTON_HELP)]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)

def get_prompt_result_keyboard() -> InlineKeyboardMarkup:
    """Create inline keyboard for prompt results"""
    keyboard = [
        [
            InlineKeyboardButton(BUTTON_REGENERATE, callback_data="regenerate_prompt"),
            InlineKeyboardButton(BUTTON_COPY_PROMPT, callback_data="copy_prompt")
        ],
        [InlineKeyboardButton(BUTTON_BACK_TO_MENU, callback_data="back_to_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_chat_keyboard() -> InlineKeyboardMarkup:
    """Create inline keyboard for chat mode"""
    keyboard = [
        [InlineKeyboardButton(BUTTON_BACK_TO_MENU, callback_data="back_to_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ═══════════════════════════════════════════════════════════════
# COMMAND HANDLERS
# ═══════════════════════════════════════════════════════════════

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command"""
    user = update.effective_user
    
    welcome_text = f"""
👋 سلام {user.first_name}!

🤖 من یک ربات پیشرفته هوش مصنوعی هستم که با <b>Groq AI</b> (مدل Llama 4 Maverick) کار می‌کنم.

<b>دو حالت کاری دارم:</b>

🎨 <b>سازنده پرامپت</b> - ایده‌های شما را به پرامپت‌های حرفه‌ای و واقع‌گرایانه تبدیل می‌کنم
💬 <b>چت هوش مصنوعی</b> - گفتگوی هوشمندانه و پاسخ به سوالات شما

<b>نحوه استفاده:</b>
• روی دکمه‌های زیر کلیک کنید
• یا مستقیماً پیام بدهید، من خودم حالت را تشخیص می‌دهم!

<i>من به صورت خودکار تشخیص می‌دهم که می‌خواهید پرامپت بسازید یا چت کنید!</i>
    """
    
    await update.message.reply_html(welcome_text, reply_markup=get_main_menu_keyboard())

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command"""
    help_text = f"""
<b>📖 راهنمای استفاده:</b>

<b>🎨 حالت سازنده پرامپت:</b>
• روی "{BUTTON_GENERATE_PROMPT}" کلیک کنید یا توضیح تصویر بدهید
• مثال: "یک زن در کافی‌شاپ در حال مطالعه کتاب"
• من یک پرامپت حرفه‌ای و واقع‌گرایانه می‌سازم

<b>💬 حالت چت:</b>
• روی "{BUTTON_AI_CHAT}" کلیک کنید یا سوال بپرسید
• مثال: "یادگیری ماشین چیست؟"
• پاسخ هوشمندانه دریافت می‌کنید

<b>🔄 تشخیص خودکار:</b>
فقط پیام بدهید، من خودم تشخیص می‌دهم!

<b>دکمه‌ها:</b>
• {BUTTON_REGENERATE} - ساخت نسخه جدید پرامپت
• {BUTTON_COPY_PROMPT} - کپی پرامپت
• {BUTTON_BACK_TO_MENU} - بازگشت به منو

<b>قدرت گرفته از:</b> meta-llama/llama-4-maverick-17b-128e-instruct
    """
    
    await update.message.reply_html(help_text, reply_markup=get_main_menu_keyboard())

# ═══════════════════════════════════════════════════════════════
# MODE HANDLERS
# ═══════════════════════════════════════════════════════════════

async def prompt_generator_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Enter Prompt Generator mode"""
    user_id = update.effective_user.id
    user_states[user_id] = MODE_PROMPT_GENERATOR
    
    text = """
🎨 <b>حالت سازنده پرامپت فعال شد</b>

توضیح تصویری که می‌خواهید بسازید را بنویسید. من آن را به یک پرامپت حرفه‌ای تبدیل می‌کنم.

<b>مثال‌ها:</b>
• "یک زن در کافی‌شاپ در حال مطالعه کتاب"
• "یک مرد در باشگاه در حال تمرین با دمبل"
• "غروب آفتاب در ساحل با درختان نخل"
• "پرتره حرفه‌ای یک مدیر تجاری"

<i>اگر شخصی را ذکر کنید، ویژگی‌های چهره حفظ می‌شود!</i>

توضیح خود را بنویسید:
    """
    
    await update.message.reply_html(text)
    return WAITING_FOR_PROMPT_INPUT

async def ai_chat_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Enter AI Chat mode"""
    user_id = update.effective_user.id
    user_states[user_id] = MODE_AI_CHAT
    
    text = """
💬 <b>حالت چت فعال شد</h>

آماده گفتگو هستم! هر سوالی دارید بپرسید:

<b>مثال‌ها:</b>
• "کامپیوتر کوانتومی را توضیح بده"
• "در نوشتن ایمیل کمکم کن"
• "بهترین روش‌های پایتون چیست؟"
• "یک جوک بگو"

<i>فقط پیام بدهید و پاسخ می‌گیرید!</i>
    """
    
    await update.message.reply_html(text, reply_markup=get_chat_keyboard())
    return WAITING_FOR_CHAT_INPUT

# ═══════════════════════════════════════════════════════════════
# MESSAGE HANDLERS
# ═══════════════════════════════════════════════════════════════

async def handle_prompt_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle user input in Prompt Generator mode"""
    user_id = update.effective_user.id
    user_description = update.message.text
    
    # Show typing indicator
    await update.message.chat.send_action(action="typing")
    
    # Generate the prompt
    generated_prompt = groq_client.generate_image_prompt(user_description)
    
    # Store for regeneration
    user_last_prompts[user_id] = user_description
    
    # Send the result
    result_text = f"""
✅ <b>پرامپت حرفه‌ای شما:</b>

<code>{generated_prompt}</code>

<i>برای کپی روی متن بالا ضربه بزنید ☝️</i>
    """
    
    await update.message.reply_html(result_text, reply_markup=get_prompt_result_keyboard())
    return ConversationHandler.END

async def handle_chat_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle user input in AI Chat mode"""
    user_message = update.message.text
    
    # Show typing indicator
    await update.message.chat.send_action(action="typing")
    
    # Generate response
    response = groq_client.chat_response(user_message)
    
    # Send the response
    await update.message.reply_html(response, reply_markup=get_chat_keyboard())
    return WAITING_FOR_CHAT_INPUT

async def handle_auto_detection(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Automatically detect mode and handle message"""
    user_id = update.effective_user.id
    user_message = update.message.text
    
    # Show typing indicator
    await update.message.chat.send_action(action="typing")
    
    # Detect mode using Groq
    detected_mode = groq_client.detect_mode(user_message)
    
    if detected_mode == MODE_PROMPT_GENERATOR:
        # Treat as prompt generation request
        user_states[user_id] = MODE_PROMPT_GENERATOR
        
        generated_prompt = groq_client.generate_image_prompt(user_message)
        user_last_prompts[user_id] = user_message
        
        result_text = f"""
🎨 <b>حالت تشخیص داده شده: سازنده پرامپت</b>

✅ <b>پرامپت حرفه‌ای شما:</b>

<code>{generated_prompt}</code>

<i>برای کپی روی متن بالا ضربه بزنید ☝️</i>
        """
        
        await update.message.reply_html(result_text, reply_markup=get_prompt_result_keyboard())
    else:
        # Treat as chat message
        user_states[user_id] = MODE_AI_CHAT
        
        response = groq_client.chat_response(user_message)
        
        await update.message.reply_html(response, reply_markup=get_chat_keyboard())

# ═══════════════════════════════════════════════════════════════
# CALLBACK HANDLERS
# ═══════════════════════════════════════════════════════════════

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline keyboard button callbacks"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    callback_data = query.data
    
    if callback_data == "regenerate_prompt":
        # Regenerate the last prompt
        if user_id in user_last_prompts:
            await query.message.chat.send_action(action="typing")
            
            last_description = user_last_prompts[user_id]
            new_prompt = groq_client.generate_image_prompt(last_description)
            
            result_text = f"""
🔄 <b>پرامپت بازسازی شده:</b>

<code>{new_prompt}</code>

<i>برای کپی روی متن بالا ضربه بزنید ☝️</i>
            """
            
            await query.edit_message_text(
                result_text,
                parse_mode="HTML",
                reply_markup=get_prompt_result_keyboard()
            )
        else:
            await query.edit_message_text(
                "❌ پرامپت قبلی یافت نشد. لطفاً با /start دوباره شروع کنید",
                reply_markup=get_main_menu_keyboard()
            )
    
    elif callback_data == "copy_prompt":
        # Acknowledge copy action
        await query.answer("✅ پرامپت آماده کپی! روی متن بالا ضربه بزنید.", show_alert=False)
    
    elif callback_data == "back_to_menu":
        # Clear user state and return to menu
        if user_id in user_states:
            del user_states[user_id]
        
        await query.edit_message_text(
            "👋 بازگشت به منوی اصلی! از دکمه‌های زیر استفاده کنید:",
            reply_markup=get_main_menu_keyboard()
        )

# ═══════════════════════════════════════════════════════════════
# ERROR HANDLER
# ═══════════════════════════════════════════════════════════════

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle errors"""
    logger.error(f"Update {update} caused error {context.error}")
    
    if update and update.effective_message:
        await update.effective_message.reply_html(
            "❌ خطایی رخ داد. لطفاً دوباره تلاش کنید یا با /start ری‌استارت کنید.",
            reply_markup=get_main_menu_keyboard()
        )

# ═══════════════════════════════════════════════════════════════
# MAIN FUNCTION
# ═══════════════════════════════════════════════════════════════

def main() -> None:
    """Start the bot"""
    
    # Validate tokens
    if TELEGRAM_BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        print("❌ لطفاً TELEGRAM_BOT_TOKEN را در فایل bot.py جایگزین کنید!")
        return
    
    if GROQ_API_KEY == "YOUR_GROQ_API_KEY_HERE":
        print("❌ لطفاً GROQ_API_KEY را در فایل bot.py جایگزین کنید!")
        return
    
    # Create application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    
    # Create conversation handlers for modes
    prompt_conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(f"^{BUTTON_GENERATE_PROMPT}$"), prompt_generator_mode)],
        states={
            WAITING_FOR_PROMPT_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_prompt_input)]
        },
        fallbacks=[CommandHandler("start", start_command)]
    )
    
    chat_conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(f"^{BUTTON_AI_CHAT}$"), ai_chat_mode)],
        states={
            WAITING_FOR_CHAT_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_chat_input)]
        },
        fallbacks=[CommandHandler("start", start_command)]
    )
    
    application.add_handler(prompt_conv_handler)
    application.add_handler(chat_conv_handler)
    
    # Callback query handler
    application.add_handler(CallbackQueryHandler(handle_callback))
    
    # Auto-detection handler (for messages not caught by conversation handlers)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_auto_detection))
    
    # Error handler
    application.add_error_handler(error_handler)
    
    # Start the bot
    print("🤖 ربات شروع شد! Ctrl+C را برای توقف فشار دهید.")
    print("=" * 50)
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
