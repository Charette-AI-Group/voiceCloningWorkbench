# Train your voice

Tab **3. Train Voice**.

The top of the tab shows the model and hardware chosen on **2. Choose Model**.

1. **Voice Name**: what to call this voice, e.g. *My Voice* or *Morning Voice*. Each voice needs a
   name of its own: if one already has this name, the app offers the next free one, such as
   *My Voice 2*. Press **Use the New Name** to train under it, or **Cancel** to choose another.
2. **Language You Spoke**: the language of your recordings.
3. **Recordings To Learn From**: every take is ticked. Untick any you do not want, such as one with
   a cough or background noise. The line below says how much you have selected and how much the
   model needs.
4. Press **Train Voice**.

The **Training** panel shows each step. On a GPU it takes seconds once the model is loaded; on a
CPU, a minute or two. The first time, the model downloads first, which can take several minutes.

When it says the voice is ready, go to **4. Test Voice**; the new voice is already selected there.

**Cancel** stops after the current step. Nothing is saved from a cancelled or failed training.

## What "training" does

The model listens to your recordings and works out a profile of your voice: its pitch, timbre and
way of speaking. That profile is saved with the voice, so speaking with it later is quick. The
model itself is not changed, which is why it works from seconds of audio rather than hours.

You can train as many voices as you like, from different recordings or with different models.
