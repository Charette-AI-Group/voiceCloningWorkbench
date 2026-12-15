# Record your voice

Tab **1. Record Voice**.

1. Choose your microphone. Press **Refresh** if you plugged one in after starting the app.
2. Set **Record For**: a number, and **Seconds** or **Minutes**. Up to 600 seconds or 30 minutes.
3. Press **Record** and read the text under **Read This Aloud**. The bar shows how far you are, and
   the **Input Level** meter shows how loud you are.
4. Recording stops by itself at the length you chose. Press **Stop** to end early; what you said
   so far is kept.

Each take appears under **Your Recordings** with its length. Select one and press **Play** (or
double-click it) to listen, or **Delete** to remove it.

## How much to record

| Model | Minimum | Best |
|-------|---------|------|
| Coqui XTTS-v2 | 6 seconds | 1 minute or more, in several takes |
| Chatterbox | 5 seconds | 15 seconds; it uses only the first 10 |
| F5-TTS | 4 seconds | 12 seconds; it uses one clip of up to 12 |

Silence at the start and end of each take is trimmed automatically before training.

## Tips for a good clone

- A quiet room with soft furnishings. Echo and background noise get cloned too.
- Keep the same distance from the microphone, about a hand's width.
- Speak naturally, with expression. A flat read gives a flat voice.
- Watch the meter: it should move well into the bar when you speak, and never show
  **Too Loud - Move Back**.
- For Chatterbox, make your best take the first one: it listens only to the first 10 seconds.
