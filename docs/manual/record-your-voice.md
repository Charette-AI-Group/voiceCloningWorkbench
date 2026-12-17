# Record your voice

Tab **1. Record Voice**.

1. Choose your microphone. Press **Refresh** if you plugged one in after starting the app.
2. Set the volume: press **Check Level** and read a few lines aloud, at the distance you will
   record from. Move **Volume** until the advice under the **Input Level** meter says
   **Good Level**, then press **Stop Checking**. Nothing is recorded while you check.
3. Set **Record For**: a number, and **Seconds** or **Minutes**. Up to 600 seconds or 30 minutes.
4. Press **Record** and read the text under **Read This Aloud**. The bar shows how far you are, and
   the meter goes on showing how loud you are. You can still move **Volume** while you record.
5. Recording stops by itself at the length you chose. Press **Stop** to end early; what you said
   so far is kept.

Each take appears under **Your Recordings** with its length. Select one and press **Play** (or
double-click it) to listen, or **Delete** to remove it.

## Setting the volume

The meter runs from -60 dB, silence, to 0 dB, the loudest a recording can hold. The loudest
moments of your speech should reach the green band, between -24 and -3 dB. A thin line marks the
loudest moment of the last second or two, and the advice under the meter goes by the last few
seconds, so it does not change between words:

| Under the meter | What to do |
|-----------------|------------|
| **Good Level** | Nothing: you are ready to record. |
| **Too Quiet - Raise the Volume** | Move **Volume** to the right, or come a little closer. A quiet take is lost in the room's hiss. |
| **Too Loud - Lower the Volume** | Move **Volume** to the left, or move back. Past 0 dB the sound is cut off, and a harsh take makes a harsh voice. |
| **Waiting for Your Voice** | Speak: the meter hears almost nothing. |

**Volume** goes from -20 to +20 dB, and the app remembers it for each microphone. It changes only
what this app records. Windows' own level for the microphone comes first: if the meter stays low
with **Volume** at the far right, raise the microphone in Windows, under **Settings > System >
Sound**: choose the microphone, then raise **Input volume**. Turning **Volume** up raises the
room's noise along with your voice, so coming closer to the microphone is better than a lot of
volume.

## How much to record

| Model | Minimum | Best |
|-------|---------|------|
| Coqui XTTS-v2 | 6 seconds | 1 minute or more, in several takes |
| Chatterbox | 5 seconds | 15 seconds; it uses only the first 10 |
| F5-TTS (v1 and Québec) | 4 seconds | 12 seconds; it uses one clip of up to 12 |

Silence at the start and end of each take is trimmed automatically before training.

## Tips for a good clone

- A quiet room with soft furnishings. Echo and background noise get cloned too.
- Keep the same distance from the microphone, about a hand's width.
- Speak naturally, with expression. A flat read gives a flat voice.
- Keep an eye on the advice under the meter while you record: it should say **Good Level**.
- For Chatterbox, make your best take the first one: it listens only to the first 10 seconds.
