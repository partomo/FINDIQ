# Use the laptop voice agent

Start the standard pipeline with the [local installation guide](INSTALLATION.md) or a [Gemini profile](CONFIGURATION.md#gemini). To use ElevenLabs Realtime, follow the [Quick Start](../README.md#quick-start).

## Talk to Fındıq

In the standard pipeline, say Fındıq's name or a supported greeting such as “hey”, “hi”, “hello”, “how are you”, “what's up”, “good morning”, “are you there?”, “wake up”, “سلام” or “درود”. A greeting by itself opens the listening window. You can include a question in the same utterance.

| What you say | What happens |
| --- | --- |
| “فندق، یه لطیفه بگو.” | Fındıq recognizes the wake phrase and answers the question. |
| “یکی دیگه بگو.” | Start speaking within 30 seconds after playback. Fındıq uses the earlier turn as context. |
| “Fandog, tell me a joke.” | This opens an English turn, including after the listening window expires. |
| “Hey, tell me a joke.” or “سلام، یه لطیفه بگو.” | A supported greeting also opens the turn. |
| “امروز چه تاریخی هست؟” or “الان ساعت چنده؟” | The host provides the Jalali date or current time using the `Asia/Tehran` clock setting. |
| “Fandog” on its own | Wait for “Yes, I'm listening.” and then ask a question. |

The standard pipeline keeps conversation context for the current host run and summarizes older turns as the model's context budget fills up. Restart the host to begin with empty conversation context. [Realtime turn-taking](CONFIGURATION.md#elevenlabs-realtime) differs from this wake-phrase flow.

## Personal memory

Personal memory stores supported facts and short notes on the laptop between runs. Commands accept common Persian and English phrasing.

| Action | Example |
| --- | --- |
| Save a fact | “Remember that my birthday is May 2.” |
| Recall a fact | “What is my birthday?” |
| Forget a fact | “Forget my birthday.” |
| Save a note | “Save a note: call the dentist.” |
| List the latest three notes | “List my notes.” |
| Remove a note | “Delete note: call the dentist.” |

If you mention a supported fact without a remember command, Fındıq asks for confirmation. Answer “yes” within 30 seconds to save it.

In the standard pipeline, recognized memory operations bypass the language model. In Realtime, the model uses the memory tool for saved personal information and explicit memory requests. A saved-fact lookup waits for the tool before speaking the stored answer. Ordinary questions, including translations, use the normal conversation path. The robot LAN session has no personal-memory tool. [Storage and provider boundaries](ARCHITECTURE.md#data-and-persistence)
