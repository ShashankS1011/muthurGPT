
# Draw spacing
IMAGE_TOP_MARGIN = 2
IMAGE_BOTTOM_MARGIN = 1
PREV_INPUT_TOP_MARGIN = 2
INPUT_INDENT_LEN = 4
TITLE_OFFSET_LEN = 4

# Directory names
PLUGIN_DIR = "muthur_plugins"
RESOURCE_DIR = "resources"
SOUND_DIR = "sounds"
ASCII_DIR = "ascii"
PROMPT_DIR = "prompts"
SAVES_DIR = "save_files"

# File names
CONFIG_NAME = "config"
PROMPT_PREFIX_NAME = "prompt_prefix"
PROMPT_SUFFIX_NAME = "prompt_suffix"


# Extensions
PROMPT_EXT = ".txt"
ASCII_IMAGE_EXT = ".txt"
SOUND_EXT = ".wav"
CONFIG_EXT = ".json"
SAVE_EXT = ".json"

# Config keys
CONFIG_KEY_DEBUG = "debug"
CONFIG_KEY_SKIP_INTRO = "skip_intro"
CONFIG_KEY_OPENAI_MODEL = "openai_model"
CONFIG_KEY_OPENAI_API_KEY = "openai_api_key"
CONFIG_KEY_GENERIC_BOT_MESSAGE = "generic_bot_message"
CONFIG_KEY_HEADER_NAME = "header_name"
CONFIG_KEY_DEFAULT_SPEED = "default_speed"
CONFIG_KEY_PROMPT_WAIT_TIME = "prompt_wait_time"
CONFIG_KEY_MAP_SPEED = "map_speed"
CONFIG_KEY_TEXT_TO_SPEECH = "text_to_speech"
CONFIG_KEY_FORCE_UPPER_CASE = "force_upper_case"
CONFIG_KEY_EXIT_WORDS = "exit_words"

# Envvars
ENVVAR_OPENAI_API_KEY = "OPENAI_API_KEY"

# LLM provider selection
CONFIG_KEY_PROVIDER = "provider"
CONFIG_KEY_MODEL = "model"
CONFIG_KEY_BASE_URL = "base_url"
CONFIG_KEY_PROVIDERS = "providers"
CONFIG_KEY_DEBUG_ERRORS = "debug_errors"

ENVVAR_PROVIDER = "MUTHUR_PROVIDER"
ENVVAR_MODEL = "MUTHUR_MODEL"
ENVVAR_BASE_URL = "MUTHUR_BASE_URL"
ENVVAR_GITHUB_TOKEN = "GITHUB_TOKEN"

# Player input that opens the plugin's help screen (no model call)
HELP_WORDS = ("help", "?", "menu", "commands")

# Player input that ends the session in plain words (no model call).
# Override with "exit_words" in config.json; an empty list turns it off.
DEFAULT_EXIT_WORDS = (
    "exit", "quit", "logout", "log off", "end session", "shut down terminal")
EXIT_CONFIRM_PROMPT = "TERMINATE SESSION? (Y/N)"
EXIT_SIGN_OFF = "SESSION TERMINATED."

# GitHub Models token lookup order: a Copilot-specific token, then the gh CLI's
# own order (GH_TOKEN before GITHUB_TOKEN), then `gh auth token`.
ENVVARS_GITHUB_TOKEN = ("COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")
ENVVAR_OLLAMA_HOST = "OLLAMA_HOST"

# In-universe error lines
ERROR_LINE_UPLINK = "SIGNAL LOST.\nUPLINK UNAVAILABLE.\nRETRY QUERY."
ERROR_LINE_REFUSED = "QUERY REJECTED.\nSECURITY PROTOCOL IN EFFECT."
