import json
import os


EMOTION_FILE = "jade_emotion.json"

ALLOWED_EMOTIONS = [
    "neutral",
    "thinking",
    "happy",
    "sad",
    "angry",
    "surprised"
]


def set_emotion(emotion):
    if emotion not in ALLOWED_EMOTIONS:
        return

    data = {
        "emotion": emotion
    }

    with open(EMOTION_FILE, "w") as file:
        json.dump(data, file)


def get_emotion():
    if not os.path.exists(EMOTION_FILE):
        return "neutral"

    try:
        with open(EMOTION_FILE, "r") as file:
            data = json.load(file)

        emotion = data.get("emotion", "neutral")

        if emotion in ALLOWED_EMOTIONS:
            return emotion

    except (json.JSONDecodeError, OSError):
        pass

    return "neutral"