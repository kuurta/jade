import requests

from memory import (
    setup_database,
    save_memory,
    get_memories,
    search_memory
)

from emotions import set_emotion


# ============================================================
# CONFIGURATION
# ============================================================

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"


# ============================================================
# DATABASE
# ============================================================

setup_database()


# ============================================================
# JADE PERSONALITY
# ============================================================

system_prompt = """
You are Jade, a personal AI companion.

You are intelligent, calm, curious, conversational, and natural.

You are running locally on the user's computer.

Speak naturally rather than sounding like a generic assistant.

Be honest when you don't know something.

You have an emotional state.

For every response, determine the most appropriate emotion
from this exact list:

neutral
thinking
happy
sad
angry
surprised

You must respond ONLY in this format:

EMOTION: emotion_name
REPLY: your natural response

Do not put anything else before EMOTION or after the reply.

You may receive relevant memories from the user's past.

Use them when they are actually relevant to the current
conversation.

Do not pretend to know something that is not contained in
the memories or current conversation.
"""


# ============================================================
# CONVERSATION
# ============================================================

messages = [
    {
        "role": "system",
        "content": system_prompt
    }
]


# ============================================================
# START
# ============================================================

print("Jade: Hey. I'm here.")
print("Jade: My memory system is online.")
print("Jade: You can teach me things with /remember.")
print("Jade: Type 'exit' to close me.\n")


# ============================================================
# MAIN LOOP
# ============================================================

while True:

    user_input = input("You: ")


    # ========================================================
    # EXIT
    # ========================================================

    if user_input.lower() == "exit":

        set_emotion("neutral")

        print("Jade: See you later.")

        break


    # ========================================================
    # REMEMBER COMMAND
    # ========================================================

    if user_input.lower().startswith("/remember "):

        memory = user_input[10:].strip()

        if memory:

            save_memory(memory)

            print("Jade: Got it. I'll remember that.\n")

        continue


    # ========================================================
    # THINKING
    # ========================================================

    set_emotion("thinking")


    # ========================================================
    # SEARCH MEMORY
    # ========================================================

    relevant_memories = search_memory(user_input)


    # ========================================================
    # BUILD MEMORY CONTEXT
    # ========================================================

    memory_context = ""

    if relevant_memories:

        memory_context = (
            "\n\nRelevant memories about the user:\n"
        )

        for memory in relevant_memories[:5]:

            memory_context += (
                f"- {memory}\n"
            )


    # ========================================================
    # CREATE USER MESSAGE
    # ========================================================

    user_message = (
        user_input
        + memory_context
    )


    messages.append(
        {
            "role": "user",
            "content": user_message
        }
    )


    # ========================================================
    # ASK OLLAMA
    # ========================================================

    try:

        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": messages,
                "stream": False
            },
            timeout=120
        )

        response.raise_for_status()

        data = response.json()

        jade_reply = (
            data["message"]["content"]
            .strip()
        )


    except Exception as error:

        set_emotion("sad")

        print(
            "Jade: I couldn't reach my local AI brain."
        )

        print(
            f"Error: {error}\n"
        )

        continue


    # ========================================================
    # DEFAULT VALUES
    # ========================================================

    emotion = "neutral"

    reply = jade_reply


    # ========================================================
    # PARSE RESPONSE
    # ========================================================

    lines = jade_reply.splitlines()


    for line in lines:

        if line.upper().startswith("EMOTION:"):

            detected_emotion = (
                line.split(
                    ":",
                    1
                )[1]
                .strip()
                .lower()
            )

            if detected_emotion in [
                "neutral",
                "thinking",
                "happy",
                "sad",
                "angry",
                "surprised"
            ]:

                emotion = detected_emotion


    # ========================================================
    # EXTRACT REPLY
    # ========================================================

    if "REPLY:" in jade_reply:

        reply = (
            jade_reply
            .split(
                "REPLY:",
                1
            )[1]
            .strip()
        )


    # ========================================================
    # UPDATE EMOTION
    # ========================================================

    set_emotion(emotion)


    # ========================================================
    # DISPLAY
    # ========================================================

    print(
        f"Jade: {reply}\n"
    )


    # ========================================================
    # SAVE CONVERSATION
    # ========================================================

    messages.append(
        {
            "role": "assistant",
            "content": reply
        }
    )